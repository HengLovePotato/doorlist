"""Unit tests for the pure business rules (no database)."""

from datetime import UTC, datetime, timedelta

import pytest

from config.errors import ApiError
from events import domain
from events.models import EventStatus, RsvpStatus

T0 = datetime(2026, 12, 12, 18, 0, tzinfo=UTC)


def party(pid: str, size: int, minutes: int) -> domain.QueuedParty:
    return domain.QueuedParty(id=pid, size=size, waitlisted_at=T0 + timedelta(minutes=minutes))


class TestStateMachine:
    @pytest.mark.parametrize(
        ("current", "target"),
        [
            (None, RsvpStatus.GOING),
            (None, RsvpStatus.WAITLISTED),
            (RsvpStatus.GOING, RsvpStatus.CANCELLED),
            (RsvpStatus.GOING, RsvpStatus.CHECKED_IN),
            (RsvpStatus.WAITLISTED, RsvpStatus.GOING),
            (RsvpStatus.WAITLISTED, RsvpStatus.CANCELLED),
            (RsvpStatus.CANCELLED, RsvpStatus.GOING),
            (RsvpStatus.CANCELLED, RsvpStatus.WAITLISTED),
            (RsvpStatus.CHECKED_IN, RsvpStatus.GOING),
        ],
    )
    def test_allowed_transitions(self, current: str | None, target: str) -> None:
        assert domain.can_transition(current, target)
        domain.assert_transition(current, target)

    @pytest.mark.parametrize(
        ("current", "target"),
        [
            (None, RsvpStatus.CHECKED_IN),
            (None, RsvpStatus.CANCELLED),
            (RsvpStatus.WAITLISTED, RsvpStatus.CHECKED_IN),
            (RsvpStatus.CANCELLED, RsvpStatus.CHECKED_IN),
            (RsvpStatus.CANCELLED, RsvpStatus.CANCELLED),
            (RsvpStatus.CHECKED_IN, RsvpStatus.CANCELLED),
            (RsvpStatus.GOING, RsvpStatus.WAITLISTED),
        ],
    )
    def test_forbidden_transitions(self, current: str | None, target: str) -> None:
        assert not domain.can_transition(current, target)
        with pytest.raises(ApiError) as err:
            domain.assert_transition(current, target)
        assert err.value.code == "invalid_transition"

    def test_seated_and_active_sets(self) -> None:
        assert {RsvpStatus.GOING, RsvpStatus.CHECKED_IN} == domain.SEATED
        assert RsvpStatus.WAITLISTED in domain.ACTIVE
        assert RsvpStatus.CANCELLED not in domain.ACTIVE


class TestSeats:
    def test_party_size_counts_the_guest(self) -> None:
        assert domain.party_size(0) == 1
        assert domain.party_size(3) == 4

    def test_seats_available_never_negative(self) -> None:
        assert domain.seats_available(10, 4) == 6
        assert domain.seats_available(10, 12) == 0

    def test_initial_status_needs_whole_party_to_fit(self) -> None:
        assert domain.initial_status(10, 8, 2) == RsvpStatus.GOING
        assert domain.initial_status(10, 9, 2) == RsvpStatus.WAITLISTED
        assert domain.initial_status(10, 10, 1) == RsvpStatus.WAITLISTED

    def test_capacity_cannot_drop_below_seated(self) -> None:
        domain.check_capacity_change(8, 8)
        with pytest.raises(ApiError) as err:
            domain.check_capacity_change(7, 8)
        assert err.value.code == "capacity_below_seated"
        assert err.value.extra["seatsTaken"] == 8

    def test_plus_one_limit(self) -> None:
        domain.check_party_fits_limit(2, 2)
        with pytest.raises(ApiError) as err:
            domain.check_party_fits_limit(3, 2)
        assert err.value.code == "too_many_plus_ones"
        assert err.value.status_code == 400


class TestWaitlist:
    def test_queue_is_first_come_first_served(self) -> None:
        queue = [party("c", 1, 30), party("a", 1, 10), party("b", 1, 20)]
        assert [p.id for p in domain.order_queue(queue)] == ["a", "b", "c"]

    def test_ties_break_on_id(self) -> None:
        queue = [party("z", 1, 0), party("m", 1, 0)]
        assert [p.id for p in domain.order_queue(queue)] == ["m", "z"]

    def test_promotes_as_many_as_fit_in_order(self) -> None:
        queue = [party("a", 2, 1), party("b", 1, 2), party("c", 3, 3)]
        assert domain.plan_promotions(capacity=10, taken=7, queue=queue) == ["a", "b"]

    def test_strict_fifo_does_not_skip_a_big_party(self) -> None:
        # Two seats free; the party at the front needs three, so nobody moves.
        queue = [party("big", 3, 1), party("small", 1, 2)]
        assert domain.plan_promotions(capacity=10, taken=8, queue=queue) == []

    def test_no_seats_no_promotions(self) -> None:
        assert domain.plan_promotions(5, 5, [party("a", 1, 1)]) == []

    def test_empty_queue(self) -> None:
        assert domain.plan_promotions(5, 0, []) == []

    def test_waitlist_position(self) -> None:
        queue = [party("b", 1, 20), party("a", 2, 10)]
        assert domain.waitlist_position(queue, "a") == 1
        assert domain.waitlist_position(queue, "b") == 2
        assert domain.waitlist_position(queue, "x") is None


class TestTiming:
    starts = T0
    ends = T0 + timedelta(hours=3)

    def test_rsvp_closes_at_deadline_or_start(self) -> None:
        deadline = T0 - timedelta(days=1)
        assert domain.rsvp_closes_at(self.starts, deadline) == deadline
        assert domain.rsvp_closes_at(self.starts, None) == self.starts

    def test_rsvp_open_until_deadline(self) -> None:
        deadline = T0 - timedelta(hours=6)
        before = deadline - timedelta(seconds=1)
        assert domain.is_rsvp_open(before, EventStatus.PUBLISHED, self.starts, deadline)
        assert not domain.is_rsvp_open(deadline, EventStatus.PUBLISHED, self.starts, deadline)
        domain.ensure_rsvp_open(before, EventStatus.PUBLISHED, self.starts, deadline)
        with pytest.raises(ApiError) as err:
            domain.ensure_rsvp_open(deadline, EventStatus.PUBLISHED, self.starts, deadline)
        assert err.value.code == "rsvp_closed"

    def test_cancelled_event_rejects_rsvps(self) -> None:
        early = T0 - timedelta(days=3)
        assert not domain.is_rsvp_open(early, EventStatus.CANCELLED, self.starts, None)
        with pytest.raises(ApiError) as err:
            domain.ensure_rsvp_open(early, EventStatus.CANCELLED, self.starts, None)
        assert err.value.code == "event_cancelled"

    def test_check_in_window_opens_two_hours_before(self) -> None:
        opens, closes = domain.check_in_window(self.starts, self.ends)
        assert opens == T0 - timedelta(hours=2)
        assert closes == self.ends

    @pytest.mark.parametrize(
        ("offset", "code"),
        [
            (timedelta(hours=-2, seconds=-1), "check_in_not_open"),
            (timedelta(hours=3), "check_in_closed"),
            (timedelta(hours=5), "check_in_closed"),
        ],
    )
    def test_check_in_outside_window(self, offset: timedelta, code: str) -> None:
        with pytest.raises(ApiError) as err:
            domain.ensure_check_in_open(T0 + offset, self.starts, self.ends)
        assert err.value.code == code

    @pytest.mark.parametrize(
        "offset", [timedelta(hours=-2), timedelta(0), timedelta(hours=2, minutes=59)]
    )
    def test_check_in_inside_window(self, offset: timedelta) -> None:
        domain.ensure_check_in_open(T0 + offset, self.starts, self.ends)

    def test_ensure_not_ended(self) -> None:
        domain.ensure_not_ended(self.ends - timedelta(seconds=1), self.ends)
        with pytest.raises(ApiError):
            domain.ensure_not_ended(self.ends, self.ends)


class TestScheduleValidation:
    def test_valid_schedule(self) -> None:
        assert (
            domain.validate_schedule(
                T0, T0 + timedelta(hours=2), T0 - timedelta(hours=1), now=T0 - timedelta(days=1)
            )
            == {}
        )

    def test_start_must_be_future_on_create(self) -> None:
        errors = domain.validate_schedule(T0, T0 + timedelta(hours=1), None, now=T0)
        assert "startsAt" in errors

    def test_past_start_allowed_on_edit(self) -> None:
        assert domain.validate_schedule(T0, T0 + timedelta(hours=1), None) == {}

    def test_too_short_and_too_long(self) -> None:
        assert "endsAt" in domain.validate_schedule(T0, T0 + timedelta(minutes=10), None)
        assert "endsAt" in domain.validate_schedule(T0, T0 + timedelta(days=8), None)

    def test_deadline_after_start(self) -> None:
        errors = domain.validate_schedule(T0, T0 + timedelta(hours=1), T0 + timedelta(minutes=1))
        assert errors == {"rsvpDeadline": ["RSVP deadline must be before the start."]}

    def test_timezone(self) -> None:
        assert domain.validate_timezone("Asia/Kuala_Lumpur")
        assert not domain.validate_timezone("Mars/Olympus_Mons")
        assert not domain.validate_timezone("")


class TestCodes:
    def test_codes_use_unambiguous_alphabet(self) -> None:
        for _ in range(200):
            code = domain.generate_code(domain.TICKET_CODE_LENGTH)
            assert len(code) == 6
            assert set(code) <= set(domain.CODE_ALPHABET)
            assert not set(code) & set("01OIL")

    def test_normalize_code(self) -> None:
        assert domain.normalize_code(" k7q-2m9 ") == "K7Q2M9"

    def test_unique_code_avoids_taken(self) -> None:
        taken = {domain.generate_code(6) for _ in range(50)}
        assert domain.unique_code(6, taken) not in taken
