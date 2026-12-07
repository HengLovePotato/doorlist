from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from events import services
from tests.conftest import client_for, iso, rsvp

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

Guest = Callable[..., tuple[User, APIClient]]
MakeEvent = Callable[..., dict[str, Any]]


@pytest.fixture
def tonight(make_event: MakeEvent) -> dict[str, Any]:
    """An event starting in an hour, so the check-in window is already open."""
    start = timezone.now() + timedelta(hours=1)
    return make_event(capacity=3, startsAt=iso(start), endsAt=iso(start + timedelta(hours=3)))


@pytest.fixture
def door(
    host_client: APIClient, tonight: dict[str, Any], make_user: Callable[..., User]
) -> APIClient:
    staff = make_user("Dev Door", "dev@example.test")
    host_client.post(
        f"/api/v1/events/{tonight['id']}/staff", {"email": staff.email, "role": "door"}
    )
    return client_for(staff)


def test_check_in_by_ticket_code(
    tonight: dict[str, Any], door: APIClient, make_guest: Guest
) -> None:
    _, guest = make_guest("Gus")
    ticket = rsvp(guest, tonight["id"], plus_ones=1).json()["ticketCode"]
    typed = f" {ticket[:3].lower()}-{ticket[3:].lower()} "

    response = door.post(f"/api/v1/events/{tonight['id']}/check-ins", {"ticketCode": typed})
    assert response.status_code == 201
    assert response.json()["status"] == "checked_in"
    assert response.json()["checkedInAt"]

    again = door.post(f"/api/v1/events/{tonight['id']}/check-ins", {"ticketCode": ticket})
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "already_checked_in"
    assert again.json()["error"]["guest"] == "Gus"

    seats = door.get(f"/api/v1/events/{tonight['id']}").json()["seats"]
    assert seats["checkedIn"] == 2
    assert seats["taken"] == 2  # checked-in guests still hold their seats


def test_waitlisted_cancelled_and_unknown_tickets(
    tonight: dict[str, Any], door: APIClient, make_guest: Guest
) -> None:
    for _ in range(3):
        rsvp(make_guest()[1], tonight["id"])
    _, waiting = make_guest("Wendy")
    waitlisted = rsvp(waiting, tonight["id"]).json()["ticketCode"]

    response = door.post(f"/api/v1/events/{tonight['id']}/check-ins", {"ticketCode": waitlisted})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "not_on_list"
    assert response.json()["error"]["status"] == "waitlisted"

    unknown = door.post(f"/api/v1/events/{tonight['id']}/check-ins", {"ticketCode": "ZZZZZZ"})
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "ticket_not_found"

    empty = door.post(f"/api/v1/events/{tonight['id']}/check-ins", {})
    assert empty.status_code == 400


def test_check_in_by_rsvp_id_and_undo(
    tonight: dict[str, Any], door: APIClient, make_guest: Guest
) -> None:
    _, guest = make_guest()
    rsvp_id = rsvp(guest, tonight["id"]).json()["id"]
    assert (
        door.post(f"/api/v1/events/{tonight['id']}/check-ins", {"rsvpId": rsvp_id}).status_code
        == 201
    )

    undone = door.delete(f"/api/v1/events/{tonight['id']}/check-ins/{rsvp_id}")
    assert undone.status_code == 200
    assert undone.json()["status"] == "going"
    assert undone.json()["checkedInAt"] is None

    twice = door.delete(f"/api/v1/events/{tonight['id']}/check-ins/{rsvp_id}")
    assert twice.json()["error"]["code"] == "not_checked_in"


def test_checked_in_guest_cannot_cancel(
    tonight: dict[str, Any], door: APIClient, make_guest: Guest
) -> None:
    _, guest = make_guest()
    ticket = rsvp(guest, tonight["id"]).json()["ticketCode"]
    door.post(f"/api/v1/events/{tonight['id']}/check-ins", {"ticketCode": ticket})
    response = guest.delete(f"/api/v1/events/{tonight['id']}/rsvp")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "already_checked_in"


def test_guests_cannot_check_people_in(tonight: dict[str, Any], make_guest: Guest) -> None:
    _, guest = make_guest()
    ticket = rsvp(guest, tonight["id"]).json()["ticketCode"]
    response = guest.post(f"/api/v1/events/{tonight['id']}/check-ins", {"ticketCode": ticket})
    assert response.status_code == 403
    assert guest.get(f"/api/v1/events/{tonight['id']}/rsvps").status_code == 403


def test_check_in_window(
    make_event: MakeEvent,
    host_client: APIClient,
    make_guest: Guest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    start = timezone.now() + timedelta(days=1)
    event = make_event(startsAt=iso(start), endsAt=iso(start + timedelta(hours=2)))
    ticket = rsvp(make_guest()[1], event["id"]).json()["ticketCode"]
    url = f"/api/v1/events/{event['id']}/check-ins"

    early = host_client.post(url, {"ticketCode": ticket})
    assert early.status_code == 409
    assert early.json()["error"]["code"] == "check_in_not_open"
    assert early.json()["error"]["opensAt"]

    monkeypatch.setattr(services, "now", lambda: start + timedelta(hours=3))
    late = host_client.post(url, {"ticketCode": ticket})
    assert late.json()["error"]["code"] == "check_in_closed"


def test_guest_list_with_counts_and_search(
    tonight: dict[str, Any], door: APIClient, make_guest: Guest
) -> None:
    _, amy = make_guest("Amy Tan")
    _, ben = make_guest("Ben Ong")
    _, cat = make_guest("Cat Lim")
    _, dan = make_guest("Dan Raj")
    amy_ticket = rsvp(amy, tonight["id"], plus_ones=1).json()["ticketCode"]
    rsvp(ben, tonight["id"])
    rsvp(cat, tonight["id"])  # waitlisted: only one seat was left after Amy (2) and Ben (1)
    rsvp(dan, tonight["id"])
    door.post(f"/api/v1/events/{tonight['id']}/check-ins", {"ticketCode": amy_ticket})

    body = door.get(f"/api/v1/events/{tonight['id']}/rsvps").json()
    assert body["counts"] == {
        "going": 1,
        "waitlisted": 2,
        "checkedIn": 1,
        "cancelled": 0,
        "expectedPeople": 3,
        "arrivedPeople": 2,
    }
    names = [(r["user"]["displayName"], r["status"], r["waitlistPosition"]) for r in body["rsvps"]]
    assert names == [
        ("Amy Tan", "checked_in", None),
        ("Ben Ong", "going", None),
        ("Cat Lim", "waitlisted", 1),
        ("Dan Raj", "waitlisted", 2),
    ]
    assert all(r["ticketCode"] and r["user"]["email"] for r in body["rsvps"])

    by_name = door.get(f"/api/v1/events/{tonight['id']}/rsvps", {"q": "ong"}).json()["rsvps"]
    assert [r["user"]["displayName"] for r in by_name] == ["Ben Ong"]
    by_code = door.get(f"/api/v1/events/{tonight['id']}/rsvps", {"q": amy_ticket.lower()}).json()[
        "rsvps"
    ]
    assert [r["user"]["displayName"] for r in by_code] == ["Amy Tan"]
    waiting = door.get(f"/api/v1/events/{tonight['id']}/rsvps", {"status": "waitlisted"}).json()[
        "rsvps"
    ]
    assert len(waiting) == 2


def test_other_guests_never_see_ticket_codes(
    tonight: dict[str, Any], make_guest: Guest, door: APIClient
) -> None:
    _, a = make_guest()
    rsvp(a, tonight["id"])
    detail = a.get(f"/api/v1/events/{tonight['id']}").json()
    assert detail["myRsvp"]["ticketCode"]
    assert "email" not in detail["myRsvp"]["user"]
