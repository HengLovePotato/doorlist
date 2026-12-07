"""Use cases: the only place that changes events, RSVPs and staff.

Every operation that can change seat usage locks the event row first
(``SELECT ... FOR UPDATE``) so two guests can never take the last seat at the
same time and waitlist promotions happen exactly once (see ADR 0004).
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from django.db import transaction
from django.db.models import Count, F, Q, QuerySet, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from accounts.models import User
from config.errors import ApiError, forbidden, not_found, validation_failed
from events import domain
from events.models import (
    Event,
    EventStaff,
    EventStatus,
    HistoryReason,
    Rsvp,
    RsvpHistory,
    RsvpStatus,
    StaffRole,
    Visibility,
)

HOST = "host"
EDITORS = frozenset({HOST, StaffRole.COHOST})
DOOR = frozenset({HOST, StaffRole.COHOST, StaffRole.DOOR})


def now() -> datetime:
    """Indirection so tests can freeze time."""
    return timezone.now()


# ---------------------------------------------------------------------------
# Reading and authorization helpers
# ---------------------------------------------------------------------------


def role_for(event: Event, user: User) -> str | None:
    if event.host_id == user.id:
        return HOST
    staff = EventStaff.objects.filter(event=event, user=user).values_list("role", flat=True).first()
    return staff


def require_role(event: Event, user: User, allowed: frozenset[str]) -> str:
    role = role_for(event, user)
    if role not in allowed:
        if role is None and not can_view(event, user):
            raise not_found("Event")
        raise forbidden()
    return role


def can_view(event: Event, user: User) -> bool:
    if event.visibility == Visibility.PUBLIC:
        return True
    if event.host_id == user.id:
        return True
    return (
        EventStaff.objects.filter(event=event, user=user).exists()
        or Rsvp.objects.filter(event=event, user=user).exists()
    )


def get_visible_event(event_id: UUID, user: User) -> Event:
    event = Event.objects.select_related("host").filter(pk=event_id).first()
    if event is None or not can_view(event, user):
        raise not_found("Event")
    return event


def _lock_event(event_id: UUID) -> Event:
    event = Event.objects.select_for_update().filter(pk=event_id).first()
    if event is None:
        raise not_found("Event")
    return event


def seats_taken(event: Event) -> int:
    total = Rsvp.objects.filter(event=event, status__in=domain.SEATED).aggregate(
        total=Coalesce(Sum(F("plus_ones") + 1), Value(0))
    )["total"]
    return int(total)


def waitlist_queue(event: Event) -> list[domain.QueuedParty]:
    rows = Rsvp.objects.filter(event=event, status=RsvpStatus.WAITLISTED).values_list(
        "id", "plus_ones", "waitlisted_at"
    )
    return [
        domain.QueuedParty(id=str(rsvp_id), size=domain.party_size(plus), waitlisted_at=at)
        for rsvp_id, plus, at in rows
        if at is not None  # guaranteed by rsvps_waitlisted_at_matches_status
    ]


def waitlist_position(rsvp: Rsvp) -> int | None:
    if rsvp.status != RsvpStatus.WAITLISTED or rsvp.waitlisted_at is None:
        return None
    ahead = (
        Rsvp.objects.filter(event_id=rsvp.event_id, status=RsvpStatus.WAITLISTED)
        .filter(
            Q(waitlisted_at__lt=rsvp.waitlisted_at)
            | Q(waitlisted_at=rsvp.waitlisted_at, id__lt=rsvp.id)
        )
        .count()
    )
    return ahead + 1


def with_stats(qs: QuerySet[Event]) -> QuerySet[Event]:
    """Annotate seat usage so lists don't need a query per event."""
    seated = Q(rsvps__status__in=domain.SEATED)
    return qs.annotate(
        taken=Coalesce(Sum(F("rsvps__plus_ones") + 1, filter=seated), Value(0)),
        waitlisted=Count("rsvps", filter=Q(rsvps__status=RsvpStatus.WAITLISTED)),
        checked_in=Coalesce(
            Sum(F("rsvps__plus_ones") + 1, filter=Q(rsvps__status=RsvpStatus.CHECKED_IN)), Value(0)
        ),
    )


def upcoming_public(limit: int = 50) -> QuerySet[Event]:
    return with_stats(
        Event.objects.select_related("host").filter(
            status=EventStatus.PUBLISHED, visibility=Visibility.PUBLIC, ends_at__gt=now()
        )
    ).order_by("starts_at")[:limit]


def hosting(user: User, include_past: bool = False) -> QuerySet[Event]:
    # A subquery (not a join on staff) keeps the seat sums from being multiplied.
    staffed = EventStaff.objects.filter(user=user).values("event_id")
    qs = Event.objects.select_related("host").filter(Q(host=user) | Q(id__in=staffed))
    if not include_past:
        qs = qs.filter(ends_at__gt=now())
    return with_stats(qs).order_by("starts_at")


def my_rsvps(user: User, scope: str = "upcoming") -> QuerySet[Rsvp]:
    qs = Rsvp.objects.select_related("event", "event__host", "user").filter(user=user)
    if scope == "past":
        return qs.filter(event__ends_at__lte=now()).order_by("-event__starts_at")
    return (
        qs.filter(event__ends_at__gt=now())
        .exclude(status=RsvpStatus.CANCELLED)
        .order_by("event__starts_at")
    )


def find_by_invite_code(code: str) -> Event:
    event = (
        Event.objects.select_related("host").filter(invite_code=domain.normalize_code(code)).first()
    )
    if event is None:
        raise not_found("Event")
    return event


@dataclass(frozen=True)
class SeatStats:
    capacity: int
    taken: int
    waitlisted: int
    checked_in: int

    @property
    def available(self) -> int:
        return domain.seats_available(self.capacity, self.taken)


def stats_for(event: Event) -> SeatStats:
    """Use annotations when present, otherwise query."""
    taken = getattr(event, "taken", None)
    if taken is None:
        annotated = with_stats(Event.objects.filter(pk=event.pk)).values(  # type: ignore[misc]
            "taken", "waitlisted", "checked_in"
        )[0]
        return SeatStats(
            event.capacity, annotated["taken"], annotated["waitlisted"], annotated["checked_in"]
        )
    return SeatStats(event.capacity, int(taken), int(event.waitlisted), int(event.checked_in))  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------


def _record(rsvp: Rsvp, previous: str | None, actor: User | None, reason: str) -> None:
    RsvpHistory.objects.create(
        rsvp=rsvp,
        from_status=previous,
        to_status=rsvp.status,
        plus_ones=rsvp.plus_ones,
        actor=actor,
        reason=reason,
    )


def _set_status(rsvp: Rsvp, target: str, at: datetime) -> str | None:
    """Apply a state-machine transition; returns the previous status (None if new)."""
    previous = None if rsvp._state.adding else rsvp.status
    domain.assert_transition(previous, target)
    rsvp.status = target
    rsvp.waitlisted_at = at if target == RsvpStatus.WAITLISTED else None
    if target != RsvpStatus.CHECKED_IN:
        rsvp.checked_in_at = None
        rsvp.checked_in_by = None
    return previous


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------


EVENT_FIELDS = (
    "title",
    "description",
    "venue",
    "starts_at",
    "ends_at",
    "timezone",
    "capacity",
    "max_plus_ones",
    "rsvp_deadline",
    "visibility",
)


def _validate_event(data: dict[str, Any], *, creating: bool) -> None:
    errors = domain.validate_schedule(
        data["starts_at"],
        data["ends_at"],
        data.get("rsvp_deadline"),
        now=now() if creating else None,
    )
    if not domain.validate_timezone(data.get("timezone", "UTC")):
        errors.setdefault("timezone", []).append("Unknown time zone.")
    if errors:
        raise validation_failed(errors)


@transaction.atomic
def create_event(host: User, data: dict[str, Any]) -> Event:
    _validate_event(data, creating=True)
    code = domain.generate_code(domain.INVITE_CODE_LENGTH)
    while Event.objects.filter(invite_code=code).exists():  # pragma: no cover - 31^8 space
        code = domain.generate_code(domain.INVITE_CODE_LENGTH)
    event = Event(host=host, invite_code=code, **{k: data[k] for k in EVENT_FIELDS if k in data})
    event.save()
    return event


@transaction.atomic
def update_event(event_id: UUID, actor: User, changes: dict[str, Any]) -> tuple[Event, list[Rsvp]]:
    """Edit an event. Raising capacity promotes waitlisted guests straight away."""
    event = _lock_event(event_id)
    require_role(event, actor, EDITORS)
    domain.ensure_event_active(event.status)

    merged = {field: changes.get(field, getattr(event, field)) for field in EVENT_FIELDS}
    _validate_event(merged, creating=False)
    if "capacity" in changes:
        domain.check_capacity_change(changes["capacity"], seats_taken(event))

    for field, value in changes.items():
        if field in EVENT_FIELDS:
            setattr(event, field, value)
    event.save()
    promoted = _promote_waitlist(event)
    return event, promoted


@transaction.atomic
def cancel_event(event_id: UUID, actor: User) -> Event:
    event = _lock_event(event_id)
    require_role(event, actor, frozenset({HOST}))
    domain.ensure_event_active(event.status)
    at = now()
    event.status = EventStatus.CANCELLED
    event.cancelled_at = at
    event.save(update_fields=["status", "cancelled_at", "updated_at"])
    for rsvp in Rsvp.objects.filter(
        event=event, status__in=[RsvpStatus.GOING, RsvpStatus.WAITLISTED]
    ):
        previous = _set_status(rsvp, RsvpStatus.CANCELLED, at)
        rsvp.save()
        _record(rsvp, previous, actor, HistoryReason.EVENT_CANCELLED)
    return event


# ---------------------------------------------------------------------------
# Staff
# ---------------------------------------------------------------------------


def list_staff(event_id: UUID, actor: User) -> QuerySet[EventStaff]:
    event = get_visible_event(event_id, actor)
    require_role(event, actor, DOOR)
    return EventStaff.objects.select_related("user").filter(event=event).order_by("added_at")


@transaction.atomic
def add_staff(event_id: UUID, actor: User, email: str, role: str) -> EventStaff:
    event = _lock_event(event_id)
    require_role(event, actor, frozenset({HOST}))
    user = User.objects.filter(email__iexact=email.strip()).first()
    if user is None:
        raise validation_failed({"email": ["No Doorlist account uses this email yet."]})
    if user.id == event.host_id:
        raise ApiError("already_host", "That person is the host.")
    staff, _created = EventStaff.objects.update_or_create(
        event=event, user=user, defaults={"role": role}
    )
    return staff


@transaction.atomic
def remove_staff(event_id: UUID, actor: User, user_id: UUID) -> None:
    event = _lock_event(event_id)
    require_role(event, actor, frozenset({HOST}))
    deleted, _ = EventStaff.objects.filter(event=event, user_id=user_id).delete()
    if not deleted:
        raise not_found("Staff member")


# ---------------------------------------------------------------------------
# RSVPs
# ---------------------------------------------------------------------------


def _promote_waitlist(event: Event) -> list[Rsvp]:
    """Give freed seats to the front of the queue. Caller holds the event lock."""
    if event.status != EventStatus.PUBLISHED:
        return []
    ids = domain.plan_promotions(event.capacity, seats_taken(event), waitlist_queue(event))
    promoted: list[Rsvp] = []
    if not ids:
        return promoted
    by_id = {str(r.id): r for r in Rsvp.objects.filter(id__in=ids)}
    at = now()
    for rsvp_id in ids:
        rsvp = by_id[rsvp_id]
        previous = _set_status(rsvp, RsvpStatus.GOING, at)
        rsvp.save()
        _record(rsvp, previous, None, HistoryReason.PROMOTED)
        promoted.append(rsvp)
    return promoted


def get_my_rsvp(event_id: UUID, user: User) -> Rsvp:
    event = get_visible_event(event_id, user)
    rsvp = Rsvp.objects.select_related("event", "user").filter(event=event, user=user).first()
    if rsvp is None:
        raise not_found("RSVP")
    return rsvp


@transaction.atomic
def create_rsvp(
    event_id: UUID,
    user: User,
    plus_ones: int = 0,
    note: str = "",
    invite_code: str | None = None,
) -> Rsvp:
    """RSVP "going": a seat if the party fits, otherwise the back of the waitlist.

    Unlisted events need the invite code the first time someone RSVPs.
    """
    event = _lock_event(event_id)
    has_code = bool(invite_code) and domain.normalize_code(invite_code or "") == event.invite_code
    if not has_code and not can_view(event, user):
        raise not_found("Event")
    at = now()
    domain.ensure_rsvp_open(at, event.status, event.starts_at, event.rsvp_deadline)
    domain.check_party_fits_limit(plus_ones, event.max_plus_ones)

    rsvp = Rsvp.objects.filter(event=event, user=user).first()
    if rsvp is not None and rsvp.status in domain.ACTIVE:
        raise ApiError(
            "already_rsvped", "You already have an RSVP for this event.", status=rsvp.status
        )
    if rsvp is None:
        codes = set(Rsvp.objects.filter(event=event).values_list("ticket_code", flat=True))
        rsvp = Rsvp(
            event=event,
            user=user,
            ticket_code=domain.unique_code(domain.TICKET_CODE_LENGTH, codes),
        )

    target = domain.initial_status(event.capacity, seats_taken(event), domain.party_size(plus_ones))
    previous = _set_status(rsvp, target, at)
    rsvp.plus_ones = plus_ones
    rsvp.note = note
    rsvp.save()
    _record(rsvp, previous, user, HistoryReason.RSVP)
    return rsvp


@transaction.atomic
def update_rsvp(
    event_id: UUID, user: User, plus_ones: int | None = None, note: str | None = None
) -> Rsvp:
    """Change party size or note. Growing a seated party needs free seats."""
    event = _lock_event(event_id)
    rsvp = Rsvp.objects.filter(event=event, user=user).first()
    if rsvp is None:
        raise not_found("RSVP")
    if rsvp.status not in (RsvpStatus.GOING, RsvpStatus.WAITLISTED):
        raise ApiError("rsvp_not_active", "Only active RSVPs can be changed.", status=rsvp.status)
    at = now()
    domain.ensure_event_active(event.status)
    domain.ensure_not_ended(at, event.ends_at)

    if plus_ones is not None and plus_ones != rsvp.plus_ones:
        growing = plus_ones > rsvp.plus_ones
        if growing:
            domain.ensure_rsvp_open(at, event.status, event.starts_at, event.rsvp_deadline)
            domain.check_party_fits_limit(plus_ones, event.max_plus_ones)
            if rsvp.status == RsvpStatus.GOING:
                extra = plus_ones - rsvp.plus_ones
                free = domain.seats_available(event.capacity, seats_taken(event))
                if extra > free:
                    raise ApiError(
                        "not_enough_seats",
                        f"Only {free} more seat(s) are free right now.",
                        seatsAvailable=free,
                    )
        rsvp.plus_ones = plus_ones
        rsvp.note = note if note is not None else rsvp.note
        rsvp.save()
        _record(rsvp, rsvp.status, user, HistoryReason.PARTY_CHANGED)
        if not growing:
            _promote_waitlist(event)
    elif note is not None:
        rsvp.note = note
        rsvp.save(update_fields=["note", "updated_at"])
    return rsvp


@transaction.atomic
def cancel_rsvp(event_id: UUID, user: User) -> tuple[Rsvp, list[Rsvp]]:
    """Cancel your RSVP; a freed seat goes to the front of the waitlist."""
    event = _lock_event(event_id)
    rsvp = Rsvp.objects.filter(event=event, user=user).first()
    if rsvp is None:
        raise not_found("RSVP")
    if rsvp.status == RsvpStatus.CHECKED_IN:
        raise ApiError("already_checked_in", "You're already checked in.")
    domain.ensure_not_ended(now(), event.ends_at)
    previous = _set_status(rsvp, RsvpStatus.CANCELLED, now())
    rsvp.save()
    _record(rsvp, previous, user, HistoryReason.CANCELLED)
    promoted = _promote_waitlist(event) if previous == RsvpStatus.GOING else []
    return rsvp, promoted


def guest_list(
    event_id: UUID, actor: User, status: str | None = None, query: str | None = None
) -> QuerySet[Rsvp]:
    event = get_visible_event(event_id, actor)
    require_role(event, actor, DOOR)
    qs = Rsvp.objects.select_related("user").filter(event=event)
    if status:
        qs = qs.filter(status=status)
    if query:
        code = domain.normalize_code(query)
        filters = Q(user__display_name__icontains=query.strip()) | Q(
            user__email__icontains=query.strip()
        )
        if code:
            filters |= Q(ticket_code=code)
        qs = qs.filter(filters)
    return qs.order_by("user__display_name")


def rsvp_history(event_id: UUID, actor: User, rsvp_id: UUID) -> QuerySet[RsvpHistory]:
    event = get_visible_event(event_id, actor)
    rsvp = Rsvp.objects.filter(event=event, pk=rsvp_id).first()
    if rsvp is None:
        raise not_found("RSVP")
    if rsvp.user_id != actor.id:
        require_role(event, actor, DOOR)
    return RsvpHistory.objects.select_related("actor").filter(rsvp=rsvp)


# ---------------------------------------------------------------------------
# Door check-in
# ---------------------------------------------------------------------------


@transaction.atomic
def check_in(
    event_id: UUID, actor: User, *, ticket_code: str | None = None, rsvp_id: UUID | None = None
) -> Rsvp:
    event = _lock_event(event_id)
    require_role(event, actor, DOOR)
    domain.ensure_event_active(event.status)
    at = now()
    domain.ensure_check_in_open(at, event.starts_at, event.ends_at)

    qs = Rsvp.objects.select_related("user").filter(event=event)
    if ticket_code:
        rsvp = qs.filter(ticket_code=domain.normalize_code(ticket_code)).first()
    elif rsvp_id:
        rsvp = qs.filter(pk=rsvp_id).first()
    else:
        raise validation_failed({"ticketCode": ["Send a ticket code or an RSVP id."]})
    if rsvp is None:
        raise ApiError("ticket_not_found", "No ticket with that code for this event.", 404)
    if rsvp.status == RsvpStatus.CHECKED_IN:
        raise ApiError(
            "already_checked_in",
            f"{rsvp.user.display_name} is already checked in.",
            checkedInAt=rsvp.checked_in_at.isoformat() if rsvp.checked_in_at else None,
            guest=rsvp.user.display_name,
        )
    if rsvp.status != RsvpStatus.GOING:
        raise ApiError(
            "not_on_list",
            f"{rsvp.user.display_name} is {rsvp.status}, not on the guest list.",
            status=rsvp.status,
            guest=rsvp.user.display_name,
        )
    previous = _set_status(rsvp, RsvpStatus.CHECKED_IN, at)
    rsvp.checked_in_at = at
    rsvp.checked_in_by = actor
    rsvp.save()
    _record(rsvp, previous, actor, HistoryReason.CHECKED_IN)
    return rsvp


@transaction.atomic
def undo_check_in(event_id: UUID, actor: User, rsvp_id: UUID) -> Rsvp:
    event = _lock_event(event_id)
    require_role(event, actor, DOOR)
    rsvp = Rsvp.objects.select_related("user").filter(event=event, pk=rsvp_id).first()
    if rsvp is None:
        raise not_found("RSVP")
    if rsvp.status != RsvpStatus.CHECKED_IN:
        raise ApiError("not_checked_in", "This guest is not checked in.", status=rsvp.status)
    previous = _set_status(rsvp, RsvpStatus.GOING, now())
    rsvp.save()
    _record(rsvp, previous, actor, HistoryReason.CHECK_IN_UNDONE)
    return rsvp
