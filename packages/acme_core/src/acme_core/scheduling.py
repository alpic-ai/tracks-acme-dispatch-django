from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from acme_core.errors import ScheduleConflict, ValidationFailed
from acme_core.validation import clean_text

MICROSECONDS_PER_HOUR = Decimal(3_600_000_000)


def as_utc(moment: datetime) -> datetime:
    if moment.utcoffset() is None:
        raise ValueError("appointment times must be timezone-aware")
    return moment.astimezone(UTC)


def hours_between(start: datetime, end: datetime) -> Decimal:
    """Exact decimal hours between two moments.

    Labor bills the real duration: no quarter-hour steps, no minimum, and no
    intermediate float that could push a line onto the wrong side of a half cent.
    """
    span = as_utc(end) - as_utc(start)
    return Decimal(span // timedelta(microseconds=1)) / MICROSECONDS_PER_HOUR


def is_weekend(moment: datetime) -> bool:
    """Saturday or Sunday in UTC, whatever the caller's local zone says."""
    return as_utc(moment).weekday() >= 5


def check_window(start: datetime, end: datetime) -> None:
    if as_utc(end) <= as_utc(start):
        raise ValidationFailed("appointment must end after it starts")


def clean_completion_notes(value) -> str | None:
    return clean_text(value, label="completion notes", max_length=2000, required=False)


@dataclass(frozen=True, slots=True)
class Booking:
    technician_id: int
    start: datetime
    end: datetime
    id: int | None = None


def overlaps(first: Booking, second: Booking) -> bool:
    """Half-open [start, end): 09:00-10:00 and 10:00-11:00 sit next to each other."""
    return as_utc(first.start) < as_utc(second.end) and as_utc(second.start) < as_utc(first.end)


def find_conflict(candidate: Booking, existing: Iterable[Booking]) -> Booking | None:
    for booked in existing:
        if booked.technician_id != candidate.technician_id:
            continue
        # Rescheduling passes the saved row in with everything else; a booking
        # that is being moved is not in the way of itself.
        if candidate.id is not None and booked.id == candidate.id:
            continue
        if overlaps(candidate, booked):
            return booked
    return None


def check_availability(candidate: Booking, existing: Iterable[Booking]) -> None:
    check_window(candidate.start, candidate.end)
    if find_conflict(candidate, existing) is not None:
        raise ScheduleConflict("technician is already booked for that time")
