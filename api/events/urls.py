from django.urls import path

from events import views

urlpatterns = [
    path("events", views.EventListView.as_view(), name="events"),
    path("events/hosting", views.HostingView.as_view(), name="events-hosting"),
    path("events/by-code/<str:code>", views.EventByCodeView.as_view(), name="events-by-code"),
    path("events/<uuid:event_id>", views.EventDetailView.as_view(), name="event-detail"),
    path("events/<uuid:event_id>/cancel", views.EventCancelView.as_view(), name="event-cancel"),
    path("events/<uuid:event_id>/staff", views.StaffListView.as_view(), name="event-staff"),
    path(
        "events/<uuid:event_id>/staff/<uuid:user_id>",
        views.StaffDetailView.as_view(),
        name="event-staff-detail",
    ),
    path("events/<uuid:event_id>/rsvp", views.MyRsvpView.as_view(), name="my-rsvp"),
    path("events/<uuid:event_id>/rsvps", views.GuestListView.as_view(), name="guest-list"),
    path(
        "events/<uuid:event_id>/rsvps/<uuid:rsvp_id>/history",
        views.RsvpHistoryView.as_view(),
        name="rsvp-history",
    ),
    path("events/<uuid:event_id>/check-ins", views.CheckInView.as_view(), name="check-ins"),
    path(
        "events/<uuid:event_id>/check-ins/<uuid:rsvp_id>",
        views.CheckInDetailView.as_view(),
        name="check-in-detail",
    ),
    path("me/rsvps", views.MyTicketsView.as_view(), name="my-tickets"),
]
