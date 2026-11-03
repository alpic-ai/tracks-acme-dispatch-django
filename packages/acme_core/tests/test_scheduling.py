from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from acme_core import ScheduleConflict, ValidationFailed
from acme_core.scheduling import (
    Booking,
    as_utc,
    check_availability,
    check_window,
    find_conflict,
    hours_between,
    is_weekend,
    overlaps,
)


def at(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2025, 3, day, hour, minute, tzinfo=UTC)


def test_naive_datetimes_are_rejected_outright():
    with pytest.raises(ValueError, match="timezone-aware"):
        as_utc(datetime(2025, 3, 12, 9))


def test_offsets_are_normalised_to_utc():
    chicago = timezone(timedelta(hours=-5))
    moment = datetime(2025, 3, 12, 4, tzinfo=chicago)
    assert as_utc(moment) == at(12, 9)


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (at(12, 9), at(12, 11), "2"),
        (at(12, 13), at(12, 14, 30), "1.5"),
        (at(12, 8), at(12, 8, 30), "0.5"),
        (at(12, 8), at(12, 8, 15), "0.25"),
        (at(12, 22), at(13, 2), "4"),
    ],
)
def test_hours_are_exact_decimals(start, end, expected):
    assert hours_between(start, end) == Decimal(expected)


def test_a_minute_is_an_exact_sixtieth_of_an_hour():
    assert hours_between(at(12, 8), at(12, 8, 1)) == Decimal(1) / Decimal(60)


def test_hours_never_arrive_as_a_float():
    assert isinstance(hours_between(at(12, 9), at(12, 11)), Decimal)


def test_hours_span_a_local_midnight_correctly():
    tokyo = timezone(timedelta(hours=9))
    start = datetime(2025, 3, 12, 23, tzinfo=tokyo)
    end = datetime(2025, 3, 13, 1, tzinfo=tokyo)
    assert hours_between(start, end) == Decimal(2)


@pytest.mark.parametrize(
    ("day", "weekend"),
    [(10, False), (11, False), (12, False), (13, False), (14, False), (15, True), (16, True)],
)
def test_weekend_is_saturday_and_sunday_in_utc(day, weekend):
    assert is_weekend(at(day, 9)) is weekend


def test_weekend_follows_utc_not_the_local_zone():
    auckland = timezone(timedelta(hours=13))
    # Saturday 09:00 in Auckland is still Friday 20:00 UTC.
    assert is_weekend(datetime(2025, 3, 15, 9, tzinfo=auckland)) is False
    # Friday 23:00 in Los Angeles has already rolled into Saturday UTC.
    los_angeles = timezone(timedelta(hours=-7))
    assert is_weekend(datetime(2025, 3, 14, 23, tzinfo=los_angeles)) is True


def test_a_window_must_have_positive_length():
    assert check_window(at(12, 9), at(12, 10)) is None
    for end in (at(12, 9), at(12, 8)):
        with pytest.raises(ValidationFailed) as caught:
            check_window(at(12, 9), end)
        assert caught.value.message == "appointment must end after it starts"
        assert caught.value.code == "validation_failed"


def test_a_one_microsecond_window_is_allowed():
    start = at(12, 9)
    assert check_window(start, start + timedelta(microseconds=1)) is None


def booking(technician_id: int, start_hour: int, end_hour: int, day: int = 12) -> Booking:
    return Booking(technician_id, at(day, start_hour), at(day, end_hour))


MORNING = booking(1, 9, 11)


@pytest.mark.parametrize(
    ("other", "conflicts"),
    [
        (booking(1, 9, 11), True),
        (booking(1, 10, 12), True),
        (booking(1, 8, 10), True),
        (booking(1, 8, 12), True),
        (booking(1, 9, 10), True),
        (booking(1, 10, 11), True),
        (booking(1, 11, 13), False),
        (booking(1, 7, 9), False),
        (booking(1, 13, 15), False),
        (booking(1, 9, 11, day=13), False),
    ],
)
def test_overlap_is_half_open(other, conflicts):
    assert overlaps(MORNING, other) is conflicts
    assert overlaps(other, MORNING) is conflicts


def test_touching_endpoints_are_back_to_back_not_a_clash():
    first = booking(1, 9, 10)
    second = booking(1, 10, 11)
    assert overlaps(first, second) is False
    assert check_availability(second, [first]) is None


def test_a_different_technician_can_take_the_same_slot():
    assert find_conflict(booking(2, 9, 11), [MORNING]) is None
    assert check_availability(booking(2, 9, 11), [MORNING]) is None


def test_a_double_booking_is_a_schedule_conflict():
    with pytest.raises(ScheduleConflict) as caught:
        check_availability(booking(1, 10, 12), [MORNING])
    assert caught.value.message == "technician is already booked for that time"
    assert caught.value.code == "schedule_conflict"


def test_the_offending_booking_comes_back_from_find_conflict():
    afternoon = booking(1, 14, 16)
    assert find_conflict(booking(1, 15, 17), [MORNING, afternoon]) is afternoon


def test_an_empty_diary_never_conflicts():
    assert find_conflict(MORNING, []) is None
    assert check_availability(MORNING, []) is None


def test_the_window_is_checked_before_the_diary():
    with pytest.raises(ValidationFailed, match="must end after it starts"):
        check_availability(Booking(1, at(12, 11), at(12, 9)), [MORNING])


def test_conflicts_are_compared_across_time_zones():
    berlin = timezone(timedelta(hours=1))
    candidate = Booking(1, datetime(2025, 3, 12, 11, tzinfo=berlin), at(12, 12))
    with pytest.raises(ScheduleConflict):
        check_availability(candidate, [MORNING])


def test_moving_a_booking_does_not_clash_with_its_own_saved_row():
    saved = Booking(1, at(12, 9), at(12, 11), id=7)
    moved = Booking(1, at(12, 10), at(12, 12), id=7)
    assert find_conflict(moved, [saved]) is None
    assert check_availability(moved, [saved]) is None


def test_moving_a_booking_still_clashes_with_a_sibling():
    saved = Booking(1, at(12, 9), at(12, 11), id=7)
    sibling = Booking(1, at(12, 13), at(12, 15), id=8)
    moved = Booking(1, at(12, 14), at(12, 16), id=7)
    with pytest.raises(ScheduleConflict):
        check_availability(moved, [saved, sibling])


def test_an_unsaved_booking_clashes_with_everything_it_touches():
    saved = Booking(1, at(12, 9), at(12, 11), id=7)
    with pytest.raises(ScheduleConflict):
        check_availability(Booking(1, at(12, 9), at(12, 11)), [saved])


def test_ids_only_match_within_the_same_technician():
    other_tech = Booking(2, at(12, 9), at(12, 11), id=7)
    assert find_conflict(Booking(1, at(12, 9), at(12, 11), id=7), [other_tech]) is None
