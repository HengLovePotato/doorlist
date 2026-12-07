"""Read-mostly admin for support staff. Seat changes must go through the API
so the waitlist rules and history are applied."""

from django.contrib import admin
from django.http import HttpRequest

from events.models import Event, EventStaff, Rsvp, RsvpHistory


class StaffInline(admin.TabularInline[EventStaff, Event]):
    model = EventStaff
    extra = 0
    autocomplete_fields = ("user",)


@admin.register(Event)
class EventAdmin(admin.ModelAdmin[Event]):
    list_display = ("title", "host", "starts_at", "capacity", "visibility", "status")
    list_filter = ("status", "visibility")
    search_fields = ("title", "venue", "invite_code", "host__email")
    readonly_fields = ("id", "invite_code", "created_at", "updated_at", "cancelled_at")
    inlines = (StaffInline,)


class HistoryInline(admin.TabularInline[RsvpHistory, Rsvp]):
    model = RsvpHistory
    extra = 0
    can_delete = False
    readonly_fields = ("from_status", "to_status", "plus_ones", "actor", "reason", "created_at")

    def has_add_permission(self, request: HttpRequest, obj: Rsvp | None = None) -> bool:
        return False


@admin.register(Rsvp)
class RsvpAdmin(admin.ModelAdmin[Rsvp]):
    list_display = ("user", "event", "status", "plus_ones", "ticket_code", "checked_in_at")
    list_filter = ("status",)
    search_fields = ("ticket_code", "user__email", "user__display_name", "event__title")
    readonly_fields = [f.name for f in Rsvp._meta.fields]
    inlines = (HistoryInline,)

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False
