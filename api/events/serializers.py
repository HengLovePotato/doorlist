"""Request validation and response shapes (camelCase on the wire)."""

from collections.abc import Iterable
from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from accounts.models import User
from accounts.serializers import PublicUserSerializer
from events import domain, services
from events.models import Event, EventStaff, Rsvp, RsvpHistory, RsvpStatus, StaffRole, Visibility

# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------


class EventWriteSerializer(serializers.Serializer[Any]):
    title = serializers.CharField(min_length=3, max_length=100)
    description = serializers.CharField(
        max_length=2000, required=False, allow_blank=True, default=""
    )
    venue = serializers.CharField(min_length=2, max_length=160)
    startsAt = serializers.DateTimeField(source="starts_at")
    endsAt = serializers.DateTimeField(source="ends_at")
    timezone = serializers.CharField(max_length=64, required=False, default="UTC")
    capacity = serializers.IntegerField(min_value=1, max_value=10000)
    maxPlusOnes = serializers.IntegerField(
        source="max_plus_ones", min_value=0, max_value=domain.MAX_PLUS_ONES_LIMIT, default=0
    )
    rsvpDeadline = serializers.DateTimeField(
        source="rsvp_deadline", required=False, allow_null=True
    )
    visibility = serializers.ChoiceField(choices=Visibility.choices, default=Visibility.PUBLIC)

    def validate_timezone(self, value: str) -> str:
        if not domain.validate_timezone(value):
            raise serializers.ValidationError("Unknown time zone.")
        return value


class RsvpWriteSerializer(serializers.Serializer[Any]):
    plusOnes = serializers.IntegerField(
        min_value=0, max_value=domain.MAX_PLUS_ONES_LIMIT, required=False, default=0
    )
    note = serializers.CharField(max_length=280, required=False, allow_blank=True, default="")
    inviteCode = serializers.CharField(
        max_length=20,
        required=False,
        allow_blank=True,
        help_text="Required the first time you RSVP to an unlisted event.",
    )


class RsvpUpdateSerializer(serializers.Serializer[Any]):
    plusOnes = serializers.IntegerField(
        min_value=0, max_value=domain.MAX_PLUS_ONES_LIMIT, required=False
    )
    note = serializers.CharField(max_length=280, required=False, allow_blank=True)


class CheckInSerializer(serializers.Serializer[Any]):
    ticketCode = serializers.CharField(max_length=20, required=False, allow_blank=False)
    rsvpId = serializers.UUIDField(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if not attrs.get("ticketCode") and not attrs.get("rsvpId"):
            raise serializers.ValidationError({"ticketCode": ["Send a ticket code or an RSVP id."]})
        return attrs


class StaffWriteSerializer(serializers.Serializer[Any]):
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=StaffRole.choices)


# ---------------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------------


class SeatsSerializer(serializers.Serializer[Any]):
    capacity = serializers.IntegerField()
    taken = serializers.IntegerField()
    available = serializers.IntegerField()
    waitlisted = serializers.IntegerField(help_text="Number of parties waiting.")
    checkedIn = serializers.IntegerField(help_text="People (including plus-ones) checked in.")


class WindowSerializer(serializers.Serializer[Any]):
    opensAt = serializers.DateTimeField()
    closesAt = serializers.DateTimeField()


class EventSummarySerializer(serializers.ModelSerializer[Event]):
    host = PublicUserSerializer()
    startsAt = serializers.DateTimeField(source="starts_at")
    endsAt = serializers.DateTimeField(source="ends_at")

    class Meta:
        model = Event
        fields = ("id", "title", "venue", "startsAt", "endsAt", "timezone", "status", "host")
        read_only_fields = fields


class RsvpSerializer(serializers.ModelSerializer[Rsvp]):
    """An RSVP. ``ticketCode`` and ``email`` only appear for the guest and event staff."""

    eventId = serializers.UUIDField(source="event_id")
    user = serializers.SerializerMethodField()
    plusOnes = serializers.IntegerField(source="plus_ones")
    partySize = serializers.IntegerField(source="party_size")
    ticketCode = serializers.SerializerMethodField()
    waitlistPosition = serializers.SerializerMethodField()
    checkedInAt = serializers.DateTimeField(source="checked_in_at", allow_null=True)
    createdAt = serializers.DateTimeField(source="created_at")
    updatedAt = serializers.DateTimeField(source="updated_at")

    class Meta:
        model = Rsvp
        fields: tuple[str, ...] = (
            "id",
            "eventId",
            "user",
            "status",
            "plusOnes",
            "partySize",
            "ticketCode",
            "note",
            "waitlistPosition",
            "checkedInAt",
            "createdAt",
            "updatedAt",
        )
        read_only_fields = fields

    def _viewer(self) -> User | None:
        viewer = self.context.get("viewer")
        return viewer if isinstance(viewer, User) else None

    def _privileged(self, rsvp: Rsvp) -> bool:
        viewer = self._viewer()
        return bool(self.context.get("staff_view")) or (
            viewer is not None and viewer.id == rsvp.user_id
        )

    @extend_schema_field(
        {
            "type": "object",
            "properties": {
                "id": {"type": "string", "format": "uuid"},
                "displayName": {"type": "string"},
                "email": {"type": "string", "format": "email"},
            },
            "required": ["id", "displayName"],
        }
    )
    def get_user(self, rsvp: Rsvp) -> dict[str, Any]:
        data: dict[str, Any] = {"id": str(rsvp.user_id), "displayName": rsvp.user.display_name}
        if self.context.get("staff_view"):
            data["email"] = rsvp.user.email
        return data

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_ticketCode(self, rsvp: Rsvp) -> str | None:
        return rsvp.ticket_code if self._privileged(rsvp) else None

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_waitlistPosition(self, rsvp: Rsvp) -> int | None:
        if rsvp.status != RsvpStatus.WAITLISTED:
            return None
        positions = self.context.get("positions")
        if isinstance(positions, dict) and str(rsvp.id) in positions:
            return int(positions[str(rsvp.id)])
        return services.waitlist_position(rsvp)


class TicketSerializer(RsvpSerializer):
    """One of my RSVPs with the event it belongs to."""

    event = EventSummarySerializer()

    class Meta(RsvpSerializer.Meta):
        fields = (*RsvpSerializer.Meta.fields, "event")
        read_only_fields = fields


class EventSerializer(serializers.ModelSerializer[Event]):
    host = PublicUserSerializer()
    startsAt = serializers.DateTimeField(source="starts_at")
    endsAt = serializers.DateTimeField(source="ends_at")
    maxPlusOnes = serializers.IntegerField(source="max_plus_ones")
    rsvpDeadline = serializers.DateTimeField(source="rsvp_deadline", allow_null=True)
    inviteCode = serializers.SerializerMethodField()
    cancelledAt = serializers.DateTimeField(source="cancelled_at", allow_null=True)
    seats = serializers.SerializerMethodField()
    myRole = serializers.SerializerMethodField()
    myRsvp = serializers.SerializerMethodField()
    rsvpOpen = serializers.SerializerMethodField()
    rsvpClosesAt = serializers.SerializerMethodField()
    checkInWindow = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields: tuple[str, ...] = (
            "id",
            "title",
            "description",
            "venue",
            "startsAt",
            "endsAt",
            "timezone",
            "capacity",
            "maxPlusOnes",
            "rsvpDeadline",
            "visibility",
            "inviteCode",
            "status",
            "cancelledAt",
            "host",
            "seats",
            "myRole",
            "myRsvp",
            "rsvpOpen",
            "rsvpClosesAt",
            "checkInWindow",
        )
        read_only_fields = fields

    def _role(self, event: Event) -> str | None:
        roles = self.context.get("roles", {})
        return roles.get(str(event.id))

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_inviteCode(self, event: Event) -> str | None:
        # Public events can be shared freely; unlisted codes stay with the team.
        if event.visibility == Visibility.PUBLIC or self._role(event):
            return event.invite_code
        return None

    @extend_schema_field(SeatsSerializer)
    def get_seats(self, event: Event) -> dict[str, int]:
        stats = services.stats_for(event)
        return {
            "capacity": stats.capacity,
            "taken": stats.taken,
            "available": stats.available,
            "waitlisted": stats.waitlisted,
            "checkedIn": stats.checked_in,
        }

    @extend_schema_field(
        serializers.ChoiceField(choices=["host", "cohost", "door"], allow_null=True)
    )
    def get_myRole(self, event: Event) -> str | None:
        return self._role(event)

    @extend_schema_field(RsvpSerializer(allow_null=True))
    def get_myRsvp(self, event: Event) -> dict[str, Any] | None:
        rsvp = self.context.get("my_rsvps", {}).get(str(event.id))
        if rsvp is None:
            return None
        return RsvpSerializer(rsvp, context={"viewer": self.context.get("viewer")}).data

    @extend_schema_field(serializers.BooleanField())
    def get_rsvpOpen(self, event: Event) -> bool:
        return domain.is_rsvp_open(
            services.now(), event.status, event.starts_at, event.rsvp_deadline
        )

    @extend_schema_field(serializers.DateTimeField())
    def get_rsvpClosesAt(self, event: Event) -> str:
        return domain.rsvp_closes_at(event.starts_at, event.rsvp_deadline).isoformat()

    @extend_schema_field(WindowSerializer)
    def get_checkInWindow(self, event: Event) -> dict[str, str]:
        opens, closes = domain.check_in_window(event.starts_at, event.ends_at)
        return {"opensAt": opens.isoformat(), "closesAt": closes.isoformat()}


def event_context(events: Iterable[Event], viewer: User) -> dict[str, Any]:
    """Pre-load the viewer's role and RSVP for many events in two queries."""
    event_list = list(events)
    ids = [e.id for e in event_list]
    roles: dict[str, str] = {
        str(event_id): role
        for event_id, role in EventStaff.objects.filter(event_id__in=ids, user=viewer).values_list(
            "event_id", "role"
        )
    }
    for event in event_list:
        if event.host_id == viewer.id:
            roles[str(event.id)] = services.HOST
    my_rsvps = {
        str(r.event_id): r
        for r in Rsvp.objects.select_related("user").filter(event_id__in=ids, user=viewer)
    }
    return {"viewer": viewer, "roles": roles, "my_rsvps": my_rsvps}


class StaffSerializer(serializers.ModelSerializer[EventStaff]):
    user = serializers.SerializerMethodField()
    addedAt = serializers.DateTimeField(source="added_at")

    class Meta:
        model = EventStaff
        fields = ("user", "role", "addedAt")
        read_only_fields = fields

    @extend_schema_field(
        {
            "type": "object",
            "properties": {
                "id": {"type": "string", "format": "uuid"},
                "displayName": {"type": "string"},
                "email": {"type": "string", "format": "email"},
            },
            "required": ["id", "displayName", "email"],
        }
    )
    def get_user(self, staff: EventStaff) -> dict[str, str]:
        return {
            "id": str(staff.user_id),
            "displayName": staff.user.display_name,
            "email": staff.user.email,
        }


class HistorySerializer(serializers.ModelSerializer[RsvpHistory]):
    fromStatus = serializers.CharField(source="from_status", allow_null=True)
    toStatus = serializers.CharField(source="to_status")
    plusOnes = serializers.IntegerField(source="plus_ones")
    actor = PublicUserSerializer(allow_null=True)
    createdAt = serializers.DateTimeField(source="created_at")

    class Meta:
        model = RsvpHistory
        fields = ("id", "fromStatus", "toStatus", "plusOnes", "reason", "actor", "createdAt")
        read_only_fields = fields


class GuestCountsSerializer(serializers.Serializer[Any]):
    going = serializers.IntegerField(help_text="Parties with a seat (not yet arrived).")
    waitlisted = serializers.IntegerField()
    checkedIn = serializers.IntegerField(help_text="Parties checked in.")
    cancelled = serializers.IntegerField()
    expectedPeople = serializers.IntegerField(help_text="People with seats, including plus-ones.")
    arrivedPeople = serializers.IntegerField(help_text="People checked in, including plus-ones.")


class GuestListSerializer(serializers.Serializer[Any]):
    counts = GuestCountsSerializer()
    rsvps = RsvpSerializer(many=True)


class RsvpChangeSerializer(serializers.Serializer[Any]):
    rsvp = RsvpSerializer()
    promoted = serializers.IntegerField(
        help_text="How many waitlisted parties got seats as a result."
    )


class EventUpdateResultSerializer(EventSerializer):
    promoted = serializers.SerializerMethodField()

    class Meta(EventSerializer.Meta):
        fields = (*EventSerializer.Meta.fields, "promoted")
        read_only_fields = fields

    @extend_schema_field(serializers.IntegerField())
    def get_promoted(self, _event: Event) -> int:
        return int(self.context.get("promoted", 0))
