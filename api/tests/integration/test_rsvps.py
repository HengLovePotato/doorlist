import threading
from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from events import services
from events.models import Rsvp, RsvpHistory
from tests.conftest import client_for, iso, rsvp

pytestmark = pytest.mark.integration

Guest = Callable[..., tuple[User, APIClient]]
MakeEvent = Callable[..., dict[str, Any]]


@pytest.mark.django_db
def test_rsvp_going_issues_a_ticket(make_event: MakeEvent, make_guest: Guest) -> None:
    event = make_event()
    _, guest = make_guest("Gina")
    response = rsvp(guest, event["id"], plus_ones=1, note="Vegetarian")
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "going"
    assert body["partySize"] == 2
    assert len(body["ticketCode"]) == 6
    assert body["waitlistPosition"] is None
    assert body["note"] == "Vegetarian"

    detail = guest.get(f"/api/v1/events/{event['id']}").json()
    assert detail["myRsvp"]["id"] == body["id"]
    assert detail["seats"]["taken"] == 2

    again = rsvp(guest, event["id"])
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "already_rsvped"


@pytest.mark.django_db
def test_full_event_puts_you_on_the_waitlist_in_order(
    make_event: MakeEvent, make_guest: Guest
) -> None:
    event = make_event(capacity=2)
    rsvp(make_guest()[1], event["id"], plus_ones=1)
    first = rsvp(make_guest()[1], event["id"]).json()
    second = rsvp(make_guest()[1], event["id"]).json()
    assert (first["status"], first["waitlistPosition"]) == ("waitlisted", 1)
    assert (second["status"], second["waitlistPosition"]) == ("waitlisted", 2)


@pytest.mark.django_db
def test_cancelling_frees_a_seat_for_the_front_of_the_queue(
    make_event: MakeEvent, make_guest: Guest
) -> None:
    event = make_event(capacity=1)
    _, going = make_guest()
    first_user, first = make_guest()
    _, second = make_guest()
    rsvp(going, event["id"])
    rsvp(first, event["id"])
    rsvp(second, event["id"])

    response = going.delete(f"/api/v1/events/{event['id']}/rsvp")
    assert response.status_code == 200
    assert response.json()["rsvp"]["status"] == "cancelled"
    assert response.json()["promoted"] == 1

    assert first.get(f"/api/v1/events/{event['id']}/rsvp").json()["status"] == "going"
    mine = second.get(f"/api/v1/events/{event['id']}/rsvp").json()
    assert (mine["status"], mine["waitlistPosition"]) == ("waitlisted", 1)

    promotion = RsvpHistory.objects.filter(rsvp__user=first_user, reason="promoted").get()
    assert promotion.actor is None
    assert (promotion.from_status, promotion.to_status) == ("waitlisted", "going")


@pytest.mark.django_db
def test_strict_fifo_keeps_a_big_party_at_the_front(
    make_event: MakeEvent, make_guest: Guest
) -> None:
    event = make_event(capacity=2)
    _, a = make_guest()
    _, b = make_guest()
    rsvp(a, event["id"])
    rsvp(b, event["id"])
    _, big = make_guest()
    _, small = make_guest()
    rsvp(big, event["id"], plus_ones=1)  # needs 2 seats
    rsvp(small, event["id"])  # needs 1

    a.delete(f"/api/v1/events/{event['id']}/rsvp")  # 1 seat free: big doesn't fit, small must wait
    assert big.get(f"/api/v1/events/{event['id']}/rsvp").json()["status"] == "waitlisted"
    assert small.get(f"/api/v1/events/{event['id']}/rsvp").json()["status"] == "waitlisted"

    b.delete(f"/api/v1/events/{event['id']}/rsvp")  # 2 free: big gets in, small still waits
    assert big.get(f"/api/v1/events/{event['id']}/rsvp").json()["status"] == "going"
    assert small.get(f"/api/v1/events/{event['id']}/rsvp").json()["waitlistPosition"] == 1


@pytest.mark.django_db
def test_plus_one_limit(make_event: MakeEvent, make_guest: Guest) -> None:
    event = make_event(maxPlusOnes=1)
    response = rsvp(make_guest()[1], event["id"], plus_ones=2)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "too_many_plus_ones"
    assert response.json()["error"]["maxPlusOnes"] == 1


@pytest.mark.django_db
def test_growing_needs_seats_and_shrinking_promotes(
    make_event: MakeEvent, make_guest: Guest
) -> None:
    event = make_event(capacity=3, maxPlusOnes=2)
    _, couple = make_guest()
    _, solo = make_guest()
    _, waiting = make_guest()
    rsvp(couple, event["id"], plus_ones=1)
    rsvp(solo, event["id"])
    rsvp(waiting, event["id"])
    url = f"/api/v1/events/{event['id']}/rsvp"

    grow = couple.patch(url, {"plusOnes": 2}, format="json")
    assert grow.status_code == 409
    assert grow.json()["error"] == {
        "code": "not_enough_seats",
        "message": "Only 0 more seat(s) are free right now.",
        "seatsAvailable": 0,
    }

    shrink = couple.patch(url, {"plusOnes": 0, "note": "Partner can't make it"}, format="json")
    assert shrink.status_code == 200
    assert shrink.json()["partySize"] == 1
    assert shrink.json()["note"] == "Partner can't make it"
    assert waiting.get(url).json()["status"] == "going"


@pytest.mark.django_db
def test_waitlisted_guest_can_change_party_without_losing_place(
    make_event: MakeEvent, make_guest: Guest
) -> None:
    event = make_event(capacity=1, maxPlusOnes=2)
    rsvp(make_guest()[1], event["id"])
    _, w = make_guest()
    rsvp(w, event["id"])
    response = w.patch(f"/api/v1/events/{event['id']}/rsvp", {"plusOnes": 2}, format="json")
    assert response.status_code == 200
    assert (response.json()["status"], response.json()["waitlistPosition"]) == ("waitlisted", 1)


@pytest.mark.django_db
def test_deadline_blocks_new_rsvps_but_not_cancellations(
    make_event: MakeEvent, make_guest: Guest, monkeypatch: pytest.MonkeyPatch
) -> None:
    start = timezone.now() + timedelta(days=3)
    event = make_event(
        startsAt=iso(start),
        endsAt=iso(start + timedelta(hours=2)),
        rsvpDeadline=iso(start - timedelta(days=1)),
    )
    _, early = make_guest()
    rsvp(early, event["id"])

    monkeypatch.setattr(services, "now", lambda: start - timedelta(hours=12))
    late = rsvp(make_guest()[1], event["id"])
    assert late.status_code == 409
    assert late.json()["error"]["code"] == "rsvp_closed"
    assert early.get(f"/api/v1/events/{event['id']}").json()["rsvpOpen"] is False

    grow = early.patch(f"/api/v1/events/{event['id']}/rsvp", {"plusOnes": 1}, format="json")
    assert grow.json()["error"]["code"] == "rsvp_closed"
    assert early.delete(f"/api/v1/events/{event['id']}/rsvp").status_code == 200


@pytest.mark.django_db
def test_rejoining_after_cancelling_goes_to_the_back(
    make_event: MakeEvent, make_guest: Guest
) -> None:
    event = make_event(capacity=1)
    _, flaky = make_guest()
    original = rsvp(flaky, event["id"]).json()["ticketCode"]
    flaky.delete(f"/api/v1/events/{event['id']}/rsvp")
    rsvp(make_guest()[1], event["id"])  # takes the seat
    _, other = make_guest()
    rsvp(other, event["id"])  # waitlisted #1

    back = rsvp(flaky, event["id"])
    assert back.status_code == 201
    assert (back.json()["status"], back.json()["waitlistPosition"]) == ("waitlisted", 2)
    # The ticket code survives so a saved ticket still works.
    assert back.json()["ticketCode"] == original


@pytest.mark.django_db
def test_cancel_twice_is_an_invalid_transition(make_event: MakeEvent, make_guest: Guest) -> None:
    event = make_event()
    _, guest = make_guest()
    rsvp(guest, event["id"])
    guest.delete(f"/api/v1/events/{event['id']}/rsvp")
    again = guest.delete(f"/api/v1/events/{event['id']}/rsvp")
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "invalid_transition"


@pytest.mark.django_db
def test_my_tickets_and_history(make_event: MakeEvent, make_guest: Guest, host: User) -> None:
    first = make_event(title="Board Game Night")
    second = make_event(title="Beach Cleanup")
    user, guest = make_guest()
    rsvp(guest, first["id"])
    created = rsvp(guest, second["id"]).json()
    guest.delete(f"/api/v1/events/{second['id']}/rsvp")

    tickets = guest.get("/api/v1/me/rsvps").json()
    assert [t["event"]["title"] for t in tickets] == ["Board Game Night"]
    assert tickets[0]["ticketCode"]

    history = guest.get(f"/api/v1/events/{second['id']}/rsvps/{created['id']}/history").json()
    assert [(h["fromStatus"], h["toStatus"], h["reason"]) for h in history] == [
        (None, "going", "rsvp"),
        ("going", "cancelled", "cancelled"),
    ]
    _, nosy = make_guest()
    peek = nosy.get(f"/api/v1/events/{second['id']}/rsvps/{created['id']}/history")
    assert peek.status_code == 403
    assert (
        client_for(host)
        .get(f"/api/v1/events/{second['id']}/rsvps/{created['id']}/history")
        .status_code
        == 200
    )
    assert user.rsvps.count() == 2


@pytest.mark.django_db(transaction=True)
def test_parallel_rsvps_never_oversell(
    make_event: MakeEvent, make_user: Callable[..., User]
) -> None:
    """Twelve people hit RSVP at once for five seats: exactly five get in."""
    event = make_event(capacity=5)
    clients = [client_for(make_user()) for _ in range(12)]
    barrier = threading.Barrier(len(clients))
    statuses: list[str] = []
    lock = threading.Lock()

    def attempt(client: APIClient) -> None:
        try:
            barrier.wait()
            body = rsvp(client, event["id"]).json()
            with lock:
                statuses.append(body["status"])
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt, args=(c,)) for c in clients]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert statuses.count("going") == 5
    assert statuses.count("waitlisted") == 7
    assert Rsvp.objects.filter(event_id=event["id"], status="going").count() == 5
