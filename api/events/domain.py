"""Pure business rules for RSVPs, seats, the waitlist and check-in.

Nothing in here touches the database or the clock: every function takes the
facts it needs and returns a decision, so the rules are easy to unit test and
the service layer stays a thin, transactional shell around them.
"""

import secrets
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from config.errors import ApiError
from events.models import EventStatus, RsvpStatus

# ---------------------------------------------------------------------------
# RSVP state machine
# ---------------------------------------------------------------------------

#: Statuses that hold seats.
SEATED: frozenset[str] = frozenset({RsvpStatus.GOING, RsvpStatus.CHECKED_IN})
#: Statuses that mean "this person is still coming / still queued".
ACTIVE: frozenset[str] = frozenset({RsvpStatus.GOING, RsvpStatus.WAITLISTED, RsvpStatus.CHECKED_IN})

#: Allowed transitions. ``None`` is "no RSVP yet".
TRANSITIONS: dict[str | None, frozenset[str]] = {
    None: frozenset({RsvpStatus.GOING, RsvpStatus.WAITLISTED}),
    RsvpStatus.GOING: frozenset({RsvpStatus.CANCELLED, RsvpStatus.CHECKED_IN}),
    RsvpStatus.WAITLISTED: frozenset({RsvpStatus.GOING, RsvpStatus.CANCELLED}),
    RsvpStatus.CANCELLED: frozenset({RsvpStatus.GOING, RsvpStatus.WAITLISTED}),
    RsvpStatus.CHECKED_IN: frozenset({RsvpStatus.GOING}),
}


def can_transition(current: str | None, target: str) -> bool:
    return target in TRANSITIONS.get(current, frozenset())


def assert_transition(current: str | None, target: str) -> None:
    if not can_transition(current, target):
        raise ApiError(
            "invalid_transition",
            f"An RSVP cannot move from {current or 'nothing'} to {target}.",
            current=current,
            target=target,
        )


# ---------------------------------------------------------------------------
# Seats and the waitlist
# ---------------------------------------------------------------------------

MAX_PLUS_ONES_LIMIT = 5


def party_size(plus_ones: int) -> int:
    return 1 + plus_ones


def seats_available(capacity: int, taken: int) -> int:
    return max(0, capacity - taken)


def initial_status(capacity: int, taken: int, size: int) -> str:
    """A new RSVP gets a seat if the whole party fits, otherwise joins the waitlist."""
    return RsvpStatus.GOING if size <= seats_available(capacity, taken) else RsvpStatus.WAITLISTED


@dataclass(frozen=True, slots=True)
class QueuedParty:
    id: str
    size: int
    waitlisted_at: datetime


def order_queue(queue: Iterable[QueuedParty]) -> list[QueuedParty]:
    """First come, first served; ties (same instant) break on id for determinism."""
    return sorted(queue, key=lambda p: (p.waitlisted_at, p.id))


def plan_promotions(capacity: int, taken: int, queue: Iterable[QueuedParty]) -> list[str]:
    """Which waitlisted parties get seats now, in order.

    Strict FIFO: we walk the queue from the front and stop at the first party
    whose whole group does not fit. Nobody jumps ahead of an earlier guest,
    even if a smaller party behind them would fit (see ADR 0003).
    """
    free = seats_available(capacity, taken)
    promoted: list[str] = []
    for party in order_queue(queue):
        if party.size > free:
            break
        promoted.append(party.id)
        free -= party.size
    return promoted


def waitlist_position(queue: Iterable[QueuedParty], rsvp_id: str) -> int | None:
    """1-based place in line, or None if not queued."""
    for index, party in enumerate(order_queue(queue), start=1):
        if party.id == rsvp_id:
            return index
    return None


def check_capacity_change(new_capacity: int, taken: int) -> None:
    if new_capacity < taken:
        raise ApiError(
            "capacity_below_seated",
            f"{taken} seats are already confirmed; capacity cannot go below that.",
            seatsTaken=taken,
        )


def check_party_fits_limit(plus_ones: int, max_plus_ones: int) -> None:
    if plus_ones < 0 or plus_ones > max_plus_ones:
        raise ApiError(
            "too_many_plus_ones",
            f"This event allows up to {max_plus_ones} plus-one(s).",
            400,
            maxPlusOnes=max_plus_ones,
        )


# ---------------------------------------------------------------------------
# Timing rules
# ---------------------------------------------------------------------------

#: Door staff can start checking guests in this long before the start time.
CHECK_IN_OPENS_BEFORE = timedelta(hours=2)


def rsvp_closes_at(starts_at: datetime, rsvp_deadline: datetime | None) -> datetime:
    return rsvp_deadline or starts_at


def is_rsvp_open(
    now: datetime, status: str, starts_at: datetime, rsvp_deadline: datetime | None
) -> bool:
    return status == EventStatus.PUBLISHED and now < rsvp_closes_at(starts_at, rsvp_deadline)


def ensure_event_active(status: str) -> None:
    if status == EventStatus.CANCELLED:
        raise ApiError("event_cancelled", "This event has been cancelled.")


def ensure_rsvp_open(
    now: datetime, status: str, starts_at: datetime, rsvp_deadline: datetime | None
) -> None:
    """New RSVPs and bigger parties are only accepted before the deadline."""
    ensure_event_active(status)
    if now >= rsvp_closes_at(starts_at, rsvp_deadline):
        raise ApiError("rsvp_closed", "RSVPs for this event are closed.")


def ensure_not_ended(now: datetime, ends_at: datetime) -> None:
    if now >= ends_at:
        raise ApiError("event_ended", "This event has already ended.")


def check_in_window(starts_at: datetime, ends_at: datetime) -> tuple[datetime, datetime]:
    return starts_at - CHECK_IN_OPENS_BEFORE, ends_at


def ensure_check_in_open(now: datetime, starts_at: datetime, ends_at: datetime) -> None:
    opens, closes = check_in_window(starts_at, ends_at)
    if now < opens:
        raise ApiError(
            "check_in_not_open",
            "Check-in opens two hours before the event starts.",
            opensAt=opens.isoformat(),
        )
    if now >= closes:
        raise ApiError("check_in_closed", "Check-in closed when the event ended.")


# ---------------------------------------------------------------------------
# Event validation
# ---------------------------------------------------------------------------

MIN_DURATION = timedelta(minutes=15)
MAX_DURATION = timedelta(days=7)


def validate_timezone(name: str) -> bool:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return False
    return True


def validate_schedule(
    starts_at: datetime,
    ends_at: datetime,
    rsvp_deadline: datetime | None,
    *,
    now: datetime | None = None,
) -> dict[str, list[str]]:
    """Return field errors for an event's times (empty dict when valid).

    ``now`` is only passed when creating an event, which must start in the future.
    """
    errors: dict[str, list[str]] = {}
    if now is not None and starts_at <= now:
        errors.setdefault("startsAt", []).append("Start time must be in the future.")
    duration = ends_at - starts_at
    if duration < MIN_DURATION:
        errors.setdefault("endsAt", []).append("Events must last at least 15 minutes.")
    elif duration > MAX_DURATION:
        errors.setdefault("endsAt", []).append("Events can last at most 7 days.")
    if rsvp_deadline is not None and rsvp_deadline > starts_at:
        errors.setdefault("rsvpDeadline", []).append("RSVP deadline must be before the start.")
    return errors


# ---------------------------------------------------------------------------
# Codes
# ---------------------------------------------------------------------------

#: No 0/O, 1/I/L: codes are read aloud at the door and typed on phones.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
TICKET_CODE_LENGTH = 6
INVITE_CODE_LENGTH = 8


def generate_code(length: int) -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


def normalize_code(raw: str) -> str:
    """Accept lower case, spaces and dashes the way people type codes."""
    return "".join(ch for ch in raw.upper() if ch.isalnum())


def unique_code(length: int, taken: Sequence[str] | set[str], attempts: int = 20) -> str:
    taken_set = set(taken)
    for _ in range(attempts):
        code = generate_code(length)
        if code not in taken_set:
            return code
    raise RuntimeError("Could not generate a unique code")  # pragma: no cover
