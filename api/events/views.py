"""HTTP layer: parse, call a service, serialize. No business rules live here."""

from typing import Any
from uuid import UUID

from django.db.models import Count, F, Sum
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from config.openapi import ERRORS
from events import services
from events.models import Event, Rsvp, RsvpStatus
from events.serializers import (
    CheckInSerializer,
    EventSerializer,
    EventUpdateResultSerializer,
    EventWriteSerializer,
    GuestListSerializer,
    HistorySerializer,
    RsvpChangeSerializer,
    RsvpSerializer,
    RsvpUpdateSerializer,
    RsvpWriteSerializer,
    StaffSerializer,
    StaffWriteSerializer,
    TicketSerializer,
    event_context,
)


def _user(request: Request) -> User:
    user = request.user
    assert isinstance(user, User)  # noqa: S101 - guaranteed by IsAuthenticated
    return user


def _event_response(event: Event, viewer: User, code: int = 200, **extra: Any) -> Response:
    fresh = services.with_stats(Event.objects.select_related("host").filter(pk=event.pk)).get()
    context = {**event_context([fresh], viewer), **extra}
    serializer_class = EventUpdateResultSerializer if "promoted" in extra else EventSerializer
    return Response(serializer_class(fresh, context=context).data, status=code)


def _limit(request: Request, default: int = 50, maximum: int = 100) -> int:
    try:
        value = int(request.query_params.get("limit", default))
    except ValueError:
        value = default
    return max(1, min(value, maximum))


LIMIT = OpenApiParameter("limit", int, description="Max items (1-100, default 50).")


class EventListView(APIView):
    @extend_schema(
        tags=["events"],
        summary="Upcoming public events",
        parameters=[LIMIT],
        responses={200: EventSerializer(many=True), **ERRORS},
    )
    def get(self, request: Request) -> Response:
        viewer = _user(request)
        events = list(services.upcoming_public(_limit(request)))
        return Response(
            EventSerializer(events, many=True, context=event_context(events, viewer)).data
        )

    @extend_schema(
        tags=["events"],
        summary="Create an event (you become its host)",
        request=EventWriteSerializer,
        responses={201: EventSerializer, **ERRORS},
    )
    def post(self, request: Request) -> Response:
        viewer = _user(request)
        serializer = EventWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = services.create_event(viewer, dict(serializer.validated_data))
        return _event_response(event, viewer, status.HTTP_201_CREATED)


class HostingView(APIView):
    @extend_schema(
        tags=["events"],
        summary="Events you host or staff",
        parameters=[OpenApiParameter("past", bool, description="Include events that have ended.")],
        responses={200: EventSerializer(many=True), **ERRORS},
    )
    def get(self, request: Request) -> Response:
        viewer = _user(request)
        include_past = request.query_params.get("past") in {"1", "true"}
        events = list(services.hosting(viewer, include_past))
        return Response(
            EventSerializer(events, many=True, context=event_context(events, viewer)).data
        )


class EventByCodeView(APIView):
    @extend_schema(
        tags=["events"],
        summary="Find an event by its invite code (works for unlisted events)",
        responses={200: EventSerializer, **ERRORS},
    )
    def get(self, request: Request, code: str) -> Response:
        return _event_response(services.find_by_invite_code(code), _user(request))


class EventDetailView(APIView):
    @extend_schema(
        tags=["events"], summary="Event details", responses={200: EventSerializer, **ERRORS}
    )
    def get(self, request: Request, event_id: UUID) -> Response:
        viewer = _user(request)
        return _event_response(services.get_visible_event(event_id, viewer), viewer)

    @extend_schema(
        tags=["events"],
        summary="Edit an event (host or co-host)",
        description="Raising capacity promotes waitlisted guests immediately. "
        "Capacity cannot go below the seats already confirmed.",
        request=EventWriteSerializer(partial=True),
        responses={200: EventUpdateResultSerializer, **ERRORS},
    )
    def patch(self, request: Request, event_id: UUID) -> Response:
        viewer = _user(request)
        # Authorize before validating so outsiders learn nothing from field errors.
        services.require_role(
            services.get_visible_event(event_id, viewer), viewer, services.EDITORS
        )
        serializer = EventWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        changes = {k: v for k, v in serializer.validated_data.items() if _sent(request, k)}
        event, promoted = services.update_event(event_id, viewer, changes)
        return _event_response(event, viewer, promoted=len(promoted))


_WIRE_NAMES = {
    "starts_at": "startsAt",
    "ends_at": "endsAt",
    "max_plus_ones": "maxPlusOnes",
    "rsvp_deadline": "rsvpDeadline",
}


def _sent(request: Request, field: str) -> bool:
    """Partial serializers fill defaults; only apply fields the client really sent."""
    return _WIRE_NAMES.get(field, field) in request.data


class EventCancelView(APIView):
    @extend_schema(
        tags=["events"],
        summary="Cancel an event (host only)",
        description="Every going or waitlisted RSVP is cancelled and recorded in its history.",
        request=None,
        responses={200: EventSerializer, **ERRORS},
    )
    def post(self, request: Request, event_id: UUID) -> Response:
        viewer = _user(request)
        return _event_response(services.cancel_event(event_id, viewer), viewer)


class StaffListView(APIView):
    @extend_schema(
        tags=["staff"], summary="Event team", responses={200: StaffSerializer(many=True), **ERRORS}
    )
    def get(self, request: Request, event_id: UUID) -> Response:
        return Response(
            StaffSerializer(services.list_staff(event_id, _user(request)), many=True).data
        )

    @extend_schema(
        tags=["staff"],
        summary="Add or change a team member (host only)",
        request=StaffWriteSerializer,
        responses={201: StaffSerializer, **ERRORS},
    )
    def post(self, request: Request, event_id: UUID) -> Response:
        serializer = StaffWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        staff = services.add_staff(
            event_id,
            _user(request),
            serializer.validated_data["email"],
            serializer.validated_data["role"],
        )
        return Response(StaffSerializer(staff).data, status=status.HTTP_201_CREATED)


class StaffDetailView(APIView):
    @extend_schema(
        tags=["staff"], summary="Remove a team member (host only)", responses={204: None, **ERRORS}
    )
    def delete(self, request: Request, event_id: UUID, user_id: UUID) -> Response:
        services.remove_staff(event_id, _user(request), user_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MyRsvpView(APIView):
    @extend_schema(
        tags=["rsvps"],
        summary="Your RSVP for this event",
        responses={200: RsvpSerializer, **ERRORS},
    )
    def get(self, request: Request, event_id: UUID) -> Response:
        viewer = _user(request)
        rsvp = services.get_my_rsvp(event_id, viewer)
        return Response(RsvpSerializer(rsvp, context={"viewer": viewer}).data)

    @extend_schema(
        tags=["rsvps"],
        summary="RSVP going",
        description="You get a seat if your whole party fits; otherwise you join the back of "
        "the waitlist and are promoted automatically, first come first served.",
        request=RsvpWriteSerializer,
        responses={201: RsvpSerializer, **ERRORS},
    )
    def post(self, request: Request, event_id: UUID) -> Response:
        viewer = _user(request)
        serializer = RsvpWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rsvp = services.create_rsvp(
            event_id,
            viewer,
            serializer.validated_data["plusOnes"],
            serializer.validated_data["note"],
            invite_code=serializer.validated_data.get("inviteCode"),
        )
        return Response(
            RsvpSerializer(rsvp, context={"viewer": viewer}).data, status=status.HTTP_201_CREATED
        )

    @extend_schema(
        tags=["rsvps"],
        summary="Change your party size or note",
        request=RsvpUpdateSerializer,
        responses={200: RsvpSerializer, **ERRORS},
    )
    def patch(self, request: Request, event_id: UUID) -> Response:
        viewer = _user(request)
        serializer = RsvpUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rsvp = services.update_rsvp(
            event_id,
            viewer,
            plus_ones=serializer.validated_data.get("plusOnes"),
            note=serializer.validated_data.get("note"),
        )
        rsvp.refresh_from_db()
        return Response(RsvpSerializer(rsvp, context={"viewer": viewer}).data)

    @extend_schema(
        tags=["rsvps"],
        summary="Cancel your RSVP",
        description="A freed seat goes to the front of the waitlist straight away.",
        responses={200: RsvpChangeSerializer, **ERRORS},
    )
    def delete(self, request: Request, event_id: UUID) -> Response:
        viewer = _user(request)
        rsvp, promoted = services.cancel_rsvp(event_id, viewer)
        return Response(
            {
                "rsvp": RsvpSerializer(rsvp, context={"viewer": viewer}).data,
                "promoted": len(promoted),
            }
        )


class MyTicketsView(APIView):
    @extend_schema(
        tags=["rsvps"],
        summary="Your tickets",
        parameters=[
            OpenApiParameter(
                "scope", str, enum=["upcoming", "past"], description="Default upcoming."
            )
        ],
        responses={200: TicketSerializer(many=True), **ERRORS},
    )
    def get(self, request: Request) -> Response:
        viewer = _user(request)
        scope = "past" if request.query_params.get("scope") == "past" else "upcoming"
        rsvps = services.my_rsvps(viewer, scope)
        return Response(TicketSerializer(rsvps, many=True, context={"viewer": viewer}).data)


class GuestListView(APIView):
    @extend_schema(
        tags=["door"],
        summary="Guest list with counts (host, co-host or door staff)",
        parameters=[
            OpenApiParameter("status", str, enum=[s.value for s in RsvpStatus]),
            OpenApiParameter("q", str, description="Name, email or ticket code."),
        ],
        responses={200: GuestListSerializer, **ERRORS},
    )
    def get(self, request: Request, event_id: UUID) -> Response:
        viewer = _user(request)
        status_filter = request.query_params.get("status") or None
        if status_filter and status_filter not in RsvpStatus.values:
            status_filter = None
        rsvps = list(
            services.guest_list(event_id, viewer, status_filter, request.query_params.get("q"))
        )
        event = services.get_visible_event(event_id, viewer)
        positions = {
            party.id: index
            for index, party in enumerate(
                services.domain.order_queue(services.waitlist_queue(event)), start=1
            )
        }
        counts = _counts(event)
        data = {
            "counts": counts,
            "rsvps": RsvpSerializer(
                rsvps,
                many=True,
                context={"viewer": viewer, "staff_view": True, "positions": positions},
            ).data,
        }
        return Response(data)


def _counts(event: Event) -> dict[str, int]:
    rows = (
        Rsvp.objects.filter(event=event)
        .values("status")
        .annotate(parties=Count("id"), people=Sum(F("plus_ones") + 1))
    )
    by_status: dict[str, dict[str, Any]] = {row["status"]: dict(row) for row in rows}

    def parties(status_value: str) -> int:
        return int(by_status.get(status_value, {}).get("parties", 0))

    def people(status_value: str) -> int:
        return int(by_status.get(status_value, {}).get("people", 0) or 0)

    return {
        "going": parties(RsvpStatus.GOING),
        "waitlisted": parties(RsvpStatus.WAITLISTED),
        "checkedIn": parties(RsvpStatus.CHECKED_IN),
        "cancelled": parties(RsvpStatus.CANCELLED),
        "expectedPeople": people(RsvpStatus.GOING) + people(RsvpStatus.CHECKED_IN),
        "arrivedPeople": people(RsvpStatus.CHECKED_IN),
    }


class RsvpHistoryView(APIView):
    @extend_schema(
        tags=["rsvps"],
        summary="Audit trail for one RSVP (the guest or event staff)",
        responses={200: HistorySerializer(many=True), **ERRORS},
    )
    def get(self, request: Request, event_id: UUID, rsvp_id: UUID) -> Response:
        history = services.rsvp_history(event_id, _user(request), rsvp_id)
        return Response(HistorySerializer(history, many=True).data)


class CheckInView(APIView):
    @extend_schema(
        tags=["door"],
        summary="Check a guest in by ticket code or RSVP id",
        description="Opens two hours before the start and closes when the event ends.",
        request=CheckInSerializer,
        responses={201: RsvpSerializer, **ERRORS},
    )
    def post(self, request: Request, event_id: UUID) -> Response:
        viewer = _user(request)
        serializer = CheckInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rsvp = services.check_in(
            event_id,
            viewer,
            ticket_code=serializer.validated_data.get("ticketCode"),
            rsvp_id=serializer.validated_data.get("rsvpId"),
        )
        return Response(
            RsvpSerializer(rsvp, context={"viewer": viewer, "staff_view": True}).data,
            status=status.HTTP_201_CREATED,
        )


class CheckInDetailView(APIView):
    @extend_schema(
        tags=["door"],
        summary="Undo a check-in",
        responses={200: RsvpSerializer, **ERRORS},
    )
    def delete(self, request: Request, event_id: UUID, rsvp_id: UUID) -> Response:
        viewer = _user(request)
        rsvp = services.undo_check_in(event_id, viewer, rsvp_id)
        return Response(RsvpSerializer(rsvp, context={"viewer": viewer, "staff_view": True}).data)
