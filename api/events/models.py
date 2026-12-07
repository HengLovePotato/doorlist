"""Events, the people who run them, and the guests who RSVP."""

import uuid
from typing import ClassVar

from django.conf import settings
from django.db import models
from django.db.models import F, Q


class EventStatus(models.TextChoices):
    PUBLISHED = "published", "Published"
    CANCELLED = "cancelled", "Cancelled"


class Visibility(models.TextChoices):
    PUBLIC = "public", "Public — listed in Discover"
    UNLISTED = "unlisted", "Unlisted — invite code only"


class StaffRole(models.TextChoices):
    COHOST = "cohost", "Co-host"
    DOOR = "door", "Door staff"


class RsvpStatus(models.TextChoices):
    GOING = "going", "Going"
    WAITLISTED = "waitlisted", "Waitlisted"
    CANCELLED = "cancelled", "Cancelled"
    CHECKED_IN = "checked_in", "Checked in"


class HistoryReason(models.TextChoices):
    RSVP = "rsvp", "Guest RSVPed"
    PARTY_CHANGED = "party_changed", "Guest changed their party"
    CANCELLED = "cancelled", "Guest cancelled"
    PROMOTED = "promoted", "Promoted from the waitlist"
    CHECKED_IN = "checked_in", "Checked in at the door"
    CHECK_IN_UNDONE = "check_in_undone", "Check-in undone"
    EVENT_CANCELLED = "event_cancelled", "Event cancelled by host"


class Event(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    host = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="hosted_events"
    )
    title = models.CharField(max_length=100)
    description = models.TextField(blank=True, default="")
    venue = models.CharField(max_length=160)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    timezone = models.CharField(max_length=64, default="UTC")
    capacity = models.PositiveIntegerField()
    max_plus_ones = models.PositiveSmallIntegerField(default=0)
    rsvp_deadline = models.DateTimeField(null=True, blank=True)
    visibility = models.CharField(
        max_length=10, choices=Visibility.choices, default=Visibility.PUBLIC
    )
    invite_code = models.CharField(max_length=8, unique=True)
    status = models.CharField(
        max_length=10, choices=EventStatus.choices, default=EventStatus.PUBLISHED
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "events"
        ordering = ("starts_at",)
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=Q(ends_at__gt=F("starts_at")), name="events_ends_after_start"
            ),
            models.CheckConstraint(
                condition=Q(capacity__gte=1) & Q(capacity__lte=10000), name="events_capacity_range"
            ),
            models.CheckConstraint(
                condition=Q(max_plus_ones__lte=5), name="events_max_plus_ones_range"
            ),
            models.CheckConstraint(
                condition=Q(rsvp_deadline__isnull=True) | Q(rsvp_deadline__lte=F("starts_at")),
                name="events_deadline_before_start",
            ),
            models.CheckConstraint(
                condition=Q(status="cancelled", cancelled_at__isnull=False)
                | Q(status="published", cancelled_at__isnull=True),
                name="events_cancelled_at_matches_status",
            ),
        ]
        indexes: ClassVar = [
            models.Index(
                fields=["starts_at"],
                name="events_upcoming_public_idx",
                condition=Q(status="published", visibility="public"),
            ),
            models.Index(fields=["host", "starts_at"], name="events_host_idx"),
        ]

    def __str__(self) -> str:
        return self.title


class EventStaff(models.Model):
    """People the host trusts to help: co-hosts edit, door staff check guests in."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="staff")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="staff_roles"
    )
    role = models.CharField(max_length=10, choices=StaffRole.choices)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "event_staff"
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["event", "user"], name="event_staff_event_user_key"),
        ]
        indexes: ClassVar = [models.Index(fields=["user"], name="event_staff_user_idx")]

    def __str__(self) -> str:
        return f"{self.user} ({self.role}) @ {self.event}"


class Rsvp(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="rsvps")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="rsvps"
    )
    status = models.CharField(max_length=12, choices=RsvpStatus.choices)
    plus_ones = models.PositiveSmallIntegerField(default=0)
    ticket_code = models.CharField(max_length=6)
    note = models.CharField(max_length=280, blank=True, default="")
    waitlisted_at = models.DateTimeField(
        null=True, blank=True, help_text="Queue position: earliest is promoted first."
    )
    checked_in_at = models.DateTimeField(null=True, blank=True)
    checked_in_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "rsvps"
        ordering = ("created_at",)
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["event", "user"], name="rsvps_event_user_key"),
            models.UniqueConstraint(fields=["event", "ticket_code"], name="rsvps_event_ticket_key"),
            models.CheckConstraint(condition=Q(plus_ones__lte=5), name="rsvps_plus_ones_range"),
            models.CheckConstraint(
                condition=Q(status="waitlisted", waitlisted_at__isnull=False)
                | (~Q(status="waitlisted") & Q(waitlisted_at__isnull=True)),
                name="rsvps_waitlisted_at_matches_status",
            ),
            models.CheckConstraint(
                condition=Q(status="checked_in", checked_in_at__isnull=False)
                | (~Q(status="checked_in") & Q(checked_in_at__isnull=True)),
                name="rsvps_checked_in_at_matches_status",
            ),
        ]
        indexes: ClassVar = [
            models.Index(
                fields=["event", "waitlisted_at"],
                name="rsvps_waitlist_queue_idx",
                condition=Q(status="waitlisted"),
            ),
            models.Index(fields=["user", "status"], name="rsvps_user_status_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.user} → {self.event} ({self.status})"

    @property
    def party_size(self) -> int:
        return 1 + self.plus_ones


class RsvpHistory(models.Model):
    """Append-only audit trail of every status or party change."""

    rsvp = models.ForeignKey(Rsvp, on_delete=models.CASCADE, related_name="history")
    # NULL (not "") means "no previous status": the RSVP was just created.
    from_status = models.CharField(  # noqa: DJ001
        max_length=12, choices=RsvpStatus.choices, null=True, blank=True
    )
    to_status = models.CharField(max_length=12, choices=RsvpStatus.choices)
    plus_ones = models.PositiveSmallIntegerField()
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        help_text="Empty when the system acted (waitlist promotion).",
    )
    reason = models.CharField(max_length=20, choices=HistoryReason.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "rsvp_history"
        ordering = ("created_at", "id")
        indexes: ClassVar = [
            models.Index(fields=["rsvp", "created_at"], name="rsvp_history_rsvp_idx")
        ]

    def __str__(self) -> str:
        return f"{self.rsvp_id}: {self.from_status} → {self.to_status} ({self.reason})"
