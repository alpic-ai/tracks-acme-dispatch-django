from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

import acme_core
from acme_core import Booking
from acme_core.pricing import format_hours
from acme_core.scheduling import overlaps


@pytest.mark.parametrize(
    ("hours", "label"),
    [
        (Decimal("100"), "100"),  # normalize() alone would print 1E+2
        (Decimal("120.00"), "120"),
        (Decimal("0.005"), "0.01"),
        (Decimal("0.004"), "0"),  # a two-second visit rounds off the label, not the bill
        (Decimal("2.675"), "2.68"),
        (Decimal("0.1000000"), "0.1"),
    ],
)
def test_the_hours_label_never_surprises(hours, label):
    assert format_hours(hours) == label


def test_overlap_is_symmetric_across_a_grid():
    day = datetime(2025, 3, 12, tzinfo=UTC)
    windows = [
        Booking(technician_id=1, start=day + timedelta(hours=a), end=day + timedelta(hours=b))
        for a, b in [(9, 10), (9, 11), (10, 12), (11, 12), (8, 13)]
    ]
    for first in windows:
        for second in windows:
            assert overlaps(first, second) == overlaps(second, first)


def test_the_rates_are_published_at_the_package_top():
    assert acme_core.LABOR_MARKUP == Decimal("1.6")
    assert acme_core.WEEKEND_SURCHARGE == Decimal("0.15")
    assert acme_core.URGENT_SURCHARGE == Decimal("0.10")


def test_containment_counts_as_overlap():
    day = datetime(2025, 3, 12, tzinfo=UTC)
    outer = Booking(technician_id=1, start=day, end=day + timedelta(hours=8))
    inner = Booking(
        technician_id=1, start=day + timedelta(hours=3), end=day + timedelta(hours=4)
    )
    assert overlaps(outer, inner)
    assert overlaps(inner, outer)
