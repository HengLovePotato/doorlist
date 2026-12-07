from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from events.models import RsvpHistory
from tests.conftest import client_for, event_payload, iso, rsvp

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

Guest = Callable[..., tuple[User, APIClient]]


def test_create_event_makes_you_the_host(make_event: Callable[..., dict[str, Any]]) -> None:
    event = make_event()
    assert event["myRole"] == "host"
    assert event["host"]["displayName"] == "Hana Host"
    assert len(event["inviteCode"]) == 8
    assert event["seats"] == {
        "capacity": 10,
        "taken": 0,
        "available": 10,
        "waitlisted": 0,
        "checkedIn": 0,
    }
    assert event["rsvpOpen"] is True
    assert event["myRsvp"] is None
    assert event["status"] == "published"


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"startsAt": iso(timezone.now() - timedelta(hours=1))}, "startsAt"),
        ({"capacity": 0}, "capacity"),
        ({"maxPlusOnes": 6}, "maxPlusOnes"),
        ({"timezone": "Mars/Base"}, "timezone"),
        ({"title": "Hi"}, "title"),
    ],
)
def test_create_event_validation(
    host_client: APIClient, overrides: dict[str, Any], field: str
) -> None:
    response = host_client.post("/api/v1/events", event_payload(**overrides), format="json")
    assert response.status_code == 400
    assert field in response.json()["error"]["fields"]


def test_end_must_follow_start_and_deadline_precede_it(host_client: APIClient) -> None:
    start = timezone.now() + timedelta(days=2)
    response = host_client.post(
        "/api/v1/events",
        event_payload(
            startsAt=iso(start),
            endsAt=iso(start + timedelta(minutes=5)),
            rsvpDeadline=iso(start + timedelta(hours=1)),
        ),
        format="json",
    )
    assert response.status_code == 400
    assert set(response.json()["error"]["fields"]) == {"endsAt", "rsvpDeadline"}


def test_discover_lists_only_upcoming_public_published_events(
    make_event: Callable[..., dict[str, Any]], host_client: APIClient, make_guest: Guest
) -> None:
    public = make_event(title="Public picnic")
    make_event(title="Secret supper", visibility="unlisted")
    cancelled = make_event(title="Called off")
    host_client.post(f"/api/v1/events/{cancelled['id']}/cancel")

    _, guest = make_guest()
    titles = [e["title"] for e in guest.get("/api/v1/events").json()]
    assert titles == [public["title"]]


def test_unlisted_event_is_hidden_until_you_have_the_code(
    make_event: Callable[..., dict[str, Any]], make_guest: Guest
) -> None:
    event = make_event(visibility="unlisted")
    _, guest = make_guest()
    assert guest.get(f"/api/v1/events/{event['id']}").status_code == 404

    found = guest.get(f"/api/v1/events/by-code/{event['inviteCode'].lower()}")
    assert found.status_code == 200
    assert found.json()["inviteCode"] is None  # guests don't get to re-share unlisted codes

    assert rsvp(guest, event["id"]).status_code == 404  # no code, no RSVP
    joined = guest.post(
        f"/api/v1/events/{event['id']}/rsvp", {"inviteCode": event["inviteCode"]}, format="json"
    )
    assert joined.status_code == 201
    assert guest.get(f"/api/v1/events/{event['id']}").status_code == 200


def test_unknown_invite_code(make_guest: Guest) -> None:
    _, guest = make_guest()
    response = guest.get("/api/v1/events/by-code/ZZZZZZZZ")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_only_host_and_cohosts_can_edit(
    make_event: Callable[..., dict[str, Any]],
    host_client: APIClient,
    make_user: Callable[..., User],
) -> None:
    event = make_event()
    cohost = make_user("Cody Cohost", "cody@example.test")
    door = make_user("Dina Door", "dina@example.test")
    stranger = make_user()
    host_client.post(
        f"/api/v1/events/{event['id']}/staff", {"email": cohost.email, "role": "cohost"}
    )
    host_client.post(f"/api/v1/events/{event['id']}/staff", {"email": door.email, "role": "door"})

    ok = client_for(cohost).patch(
        f"/api/v1/events/{event['id']}", {"venue": "Hall B"}, format="json"
    )
    assert ok.status_code == 200
    assert ok.json()["venue"] == "Hall B"
    assert ok.json()["myRole"] == "cohost"

    for user in (door, stranger):
        denied = client_for(user).patch(
            f"/api/v1/events/{event['id']}", {"venue": "X"}, format="json"
        )
        assert denied.status_code == 403
        assert denied.json()["error"]["code"] == "forbidden"


def test_capacity_cannot_drop_below_confirmed_seats(
    make_event: Callable[..., dict[str, Any]], host_client: APIClient, make_guest: Guest
) -> None:
    event = make_event(capacity=5)
    for _ in range(2):
        rsvp(make_guest()[1], event["id"], plus_ones=1)  # 4 seats taken
    response = host_client.patch(f"/api/v1/events/{event['id']}", {"capacity": 3}, format="json")
    assert response.status_code == 409
    assert response.json()["error"] == {
        "code": "capacity_below_seated",
        "message": "4 seats are already confirmed; capacity cannot go below that.",
        "seatsTaken": 4,
    }


def test_raising_capacity_promotes_the_waitlist(
    make_event: Callable[..., dict[str, Any]], host_client: APIClient, make_guest: Guest
) -> None:
    event = make_event(capacity=1)
    rsvp(make_guest()[1], event["id"])
    waiting = [rsvp(make_guest()[1], event["id"]).json() for _ in range(3)]
    assert {w["status"] for w in waiting} == {"waitlisted"}

    response = host_client.patch(f"/api/v1/events/{event['id']}", {"capacity": 3}, format="json")
    assert response.status_code == 200
    assert response.json()["promoted"] == 2
    assert response.json()["seats"]["taken"] == 3
    assert response.json()["seats"]["waitlisted"] == 1


def test_cancelling_an_event_cancels_every_active_rsvp(
    make_event: Callable[..., dict[str, Any]], host_client: APIClient, make_guest: Guest
) -> None:
    event = make_event(capacity=1)
    _, going = make_guest()
    _, waiting = make_guest()
    rsvp(going, event["id"])
    rsvp(waiting, event["id"])

    assert going.post(f"/api/v1/events/{event['id']}/cancel").status_code == 403
    response = host_client.post(f"/api/v1/events/{event['id']}/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["rsvpOpen"] is False

    for client in (going, waiting):
        mine = client.get(f"/api/v1/events/{event['id']}/rsvp").json()
        assert mine["status"] == "cancelled"
    assert RsvpHistory.objects.filter(reason="event_cancelled").count() == 2

    again = host_client.post(f"/api/v1/events/{event['id']}/cancel")
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "event_cancelled"
    assert rsvp(make_guest()[1], event["id"]).json()["error"]["code"] == "event_cancelled"


def test_hosting_lists_hosted_and_staffed_events_with_correct_seat_counts(
    make_event: Callable[..., dict[str, Any]],
    host_client: APIClient,
    make_user: Callable[..., User],
    make_guest: Guest,
) -> None:
    event = make_event(capacity=20)
    helpers = [make_user() for _ in range(3)]
    for helper in helpers:
        host_client.post(
            f"/api/v1/events/{event['id']}/staff", {"email": helper.email, "role": "door"}
        )
    rsvp(make_guest()[1], event["id"], plus_ones=2)

    # Several staff rows must not multiply the seat sum.
    hosted = host_client.get("/api/v1/events/hosting").json()
    assert [(e["id"], e["seats"]["taken"], e["myRole"]) for e in hosted] == [
        (event["id"], 3, "host")
    ]

    staffed = client_for(helpers[0]).get("/api/v1/events/hosting").json()
    assert [(e["id"], e["myRole"]) for e in staffed] == [(event["id"], "door")]


def test_staff_management(
    make_event: Callable[..., dict[str, Any]],
    host_client: APIClient,
    make_user: Callable[..., User],
    host: User,
) -> None:
    event = make_event()
    helper = make_user("Hal Helper", "hal@example.test")
    url = f"/api/v1/events/{event['id']}/staff"

    unknown = host_client.post(url, {"email": "ghost@example.test", "role": "door"})
    assert unknown.status_code == 400
    assert "email" in unknown.json()["error"]["fields"]
    assert (
        host_client.post(url, {"email": host.email, "role": "door"}).json()["error"]["code"]
        == "already_host"
    )

    added = host_client.post(url, {"email": "HAL@example.test", "role": "door"})
    assert added.status_code == 201
    assert added.json()["role"] == "door"
    promoted = host_client.post(url, {"email": helper.email, "role": "cohost"})
    assert promoted.json()["role"] == "cohost"

    assert client_for(helper).post(url, {"email": host.email, "role": "door"}).status_code == 403
    team = client_for(helper).get(url).json()
    assert [(m["user"]["displayName"], m["role"]) for m in team] == [("Hal Helper", "cohost")]

    assert host_client.delete(f"{url}/{helper.id}").status_code == 204
    assert host_client.delete(f"{url}/{helper.id}").status_code == 404
