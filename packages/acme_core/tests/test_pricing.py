from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from acme_core import Priority
from acme_core.pricing import (
    LaborItem,
    PartItem,
    format_hours,
    labor_amount,
    labor_line,
    part_amount,
    part_line,
    price_invoice,
)

WEEKDAY = 12
SATURDAY = 15
SUNDAY = 16


def at(day: int, hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2025, 3, day, hour, minute, second, tzinfo=UTC)


def labor(
    hourly_cost_cents: int,
    *,
    minutes: int = 60,
    day: int = WEEKDAY,
    appointment_id: int = 1,
    technician_name: str = "Dana Reyes",
) -> LaborItem:
    start = at(day, 9)
    return LaborItem(
        appointment_id=appointment_id,
        technician_name=technician_name,
        hourly_cost_cents=hourly_cost_cents,
        start=start,
        end=start + timedelta(minutes=minutes),
    )


def test_hours_come_from_the_window():
    assert labor(5000, minutes=90).hours == Decimal("1.5")


@pytest.mark.parametrize(
    ("minutes", "rate", "expected"),
    [
        (120, 5000, 16000),
        (90, 8000, 19200),
        (60, 5000, 8000),
        (30, 3333, 2666),
        (15, 4444, 1778),
        (45, 6667, 8000),
        (1, 6000, 160),
    ],
)
def test_labor_is_hours_times_rate_times_markup(minutes, rate, expected):
    assert labor_amount(labor(rate, minutes=minutes)) == expected


def test_a_labor_line_landing_on_a_half_cent_rounds_up():
    # 18m45s at 4501c/h is 2250.5 to the cent; half-to-even would say 2250.
    item = LaborItem(1, "Dana Reyes", 4501, at(WEEKDAY, 9), at(WEEKDAY, 9, 18, 45))
    assert item.hours == Decimal("0.3125")
    assert labor_amount(item) == 2251


@pytest.mark.parametrize("day", [SATURDAY, SUNDAY])
def test_weekend_work_carries_the_surcharge(day):
    assert labor_amount(labor(5000, minutes=120, day=day)) == 18400
    assert labor(5000, day=day).weekend is True


@pytest.mark.parametrize("day", [10, 11, 12, 13, 14])
def test_weekday_work_does_not(day):
    assert labor_amount(labor(5000, minutes=120, day=day)) == 16000
    assert labor(5000, day=day).weekend is False


def test_the_start_decides_even_when_the_work_runs_into_monday():
    item = LaborItem(1, "Dana Reyes", 5000, at(SUNDAY, 23), at(17, 1))
    assert item.weekend is True
    assert labor_amount(item) == 18400


def test_a_shift_starting_monday_morning_is_not_weekend_work():
    item = LaborItem(1, "Dana Reyes", 5000, at(17, 0), at(17, 2))
    assert item.weekend is False
    assert labor_amount(item) == 16000


def test_the_surcharge_applies_after_the_labor_line_is_rounded():
    # 1.5h at 4007c/h is 9616.8, rounded to 9617; 9617 x 1.15 = 11059.55 -> 11060.
    # Surcharging the raw 9616.8 instead would land a cent low, on 11059.
    item = LaborItem(1, "Dana Reyes", 4007, at(SATURDAY, 9), at(SATURDAY, 10, 30))
    assert labor_amount(item) == 11060


def part(quantity: int, unit_price_cents: int, *, job_part_id: int = 1) -> PartItem:
    return PartItem(
        job_part_id=job_part_id,
        sku="IGN-4420",
        name="Hot surface igniter",
        quantity=quantity,
        unit_price_cents=unit_price_cents,
    )


@pytest.mark.parametrize(
    ("quantity", "price", "expected"),
    [(3, 1299, 3897), (1, 1299, 1299), (12, 25, 300), (7, 100000, 700000)],
)
def test_a_part_line_is_quantity_times_the_captured_price(quantity, price, expected):
    assert part_amount(part(quantity, price)) == expected


def test_part_lines_take_the_price_they_were_handed():
    # The captured price is what the invoice bills, whatever the catalogue says now.
    assert part_amount(part(2, 999)) == 1998


@pytest.mark.parametrize(
    ("minutes", "expected"),
    [(120, "2"), (90, "1.5"), (60, "1"), (30, "0.5"), (15, "0.25"), (18, "0.3"), (20, "0.33")],
)
def test_hours_read_naturally_on_the_invoice(minutes, expected):
    assert format_hours(Decimal(minutes) / 60) == expected


def test_a_labor_line_names_the_technician_the_hours_and_the_day():
    line = labor_line(labor(8000, minutes=90, technician_name="Dana Reyes"))
    assert line.kind == "labor"
    assert line.description == "Dana Reyes — 1.5h on 2025-03-12"
    assert line.quantity == Decimal("1.5")
    assert line.unit_cents == 8000
    assert line.amount_cents == 19200
    assert line.weekend is False


def test_a_weekend_labor_line_says_so():
    line = labor_line(labor(5000, minutes=120, day=SATURDAY))
    assert line.description == "Dana Reyes — 2h on 2025-03-15"
    assert line.amount_cents == 18400
    assert line.weekend is True


def test_a_part_line_names_the_sku_and_the_part():
    line = part_line(part(3, 1299))
    assert line.kind == "part"
    assert line.description == "IGN-4420 — Hot surface igniter"
    assert line.quantity == 3
    assert line.unit_cents == 1299
    assert line.amount_cents == 3897
    assert line.weekend is False


def test_labor_and_parts_are_summed_separately():
    priced = price_invoice(
        priority=Priority.NORMAL, labor=[labor(8000, minutes=90)], parts=[part(3, 1299)]
    )
    assert priced.labor_cents == 19200
    assert priced.parts_cents == 3897
    assert priced.total_cents == 23097


def test_an_empty_job_prices_to_nothing():
    priced = price_invoice(priority=Priority.NORMAL, labor=[], parts=[])
    assert (priced.labor_cents, priced.parts_cents, priced.total_cents) == (0, 0, 0)
    assert priced.line_items == ()


def test_labor_lines_come_first_ordered_by_appointment_start():
    late = LaborItem(9, "Ines Brandt", 5000, at(WEEKDAY, 15), at(WEEKDAY, 16))
    early = LaborItem(11, "Tom Okada", 5000, at(WEEKDAY, 9), at(WEEKDAY, 10))
    priced = price_invoice(
        priority=Priority.NORMAL, labor=[late, early], parts=[part(1, 500, job_part_id=4)]
    )
    assert [line.kind for line in priced.line_items] == ["labor", "labor", "part"]
    assert [line.description.split(" — ")[0] for line in priced.line_items[:2]] == [
        "Tom Okada",
        "Ines Brandt",
    ]


def test_appointments_at_the_same_moment_fall_back_to_their_id():
    first = LaborItem(4, "Ines Brandt", 5000, at(WEEKDAY, 9), at(WEEKDAY, 10))
    second = LaborItem(2, "Tom Okada", 5000, at(WEEKDAY, 9), at(WEEKDAY, 10))
    priced = price_invoice(priority=Priority.NORMAL, labor=[first, second], parts=[])
    assert [line.description.split(" — ")[0] for line in priced.line_items] == [
        "Tom Okada",
        "Ines Brandt",
    ]


def test_part_lines_are_ordered_by_job_part_id():
    priced = price_invoice(
        priority=Priority.NORMAL,
        labor=[],
        parts=[part(1, 100, job_part_id=31), part(1, 200, job_part_id=7)],
    )
    assert [line.unit_cents for line in priced.line_items] == [200, 100]


def test_the_same_part_recorded_twice_stays_two_lines():
    priced = price_invoice(
        priority=Priority.NORMAL,
        labor=[],
        parts=[part(2, 1299, job_part_id=1), part(3, 1299, job_part_id=2)],
    )
    assert len(priced.line_items) == 2
    assert priced.parts_cents == 2598 + 3897


@pytest.mark.parametrize("priority", [Priority.LOW, Priority.NORMAL])
def test_low_and_normal_jobs_bill_the_plain_total(priority):
    priced = price_invoice(
        priority=priority, labor=[labor(8000, minutes=90)], parts=[part(3, 1299)]
    )
    assert priced.total_cents == 23097


def test_an_urgent_job_adds_a_tenth_to_the_total():
    priced = price_invoice(
        priority=Priority.URGENT, labor=[labor(8000, minutes=90)], parts=[part(3, 1299)]
    )
    assert priced.labor_cents == 19200
    assert priced.parts_cents == 3897
    # 23097 x 1.1 = 25406.7
    assert priced.total_cents == 25407


def test_the_urgent_multiplier_leaves_the_lines_alone():
    priced = price_invoice(
        priority=Priority.URGENT, labor=[labor(8000, minutes=90)], parts=[part(3, 1299)]
    )
    assert [line.amount_cents for line in priced.line_items] == [19200, 3897]
    assert sum(line.amount_cents for line in priced.line_items) != priced.total_cents


def test_the_urgent_multiplier_rounds_half_away_from_zero():
    # 8000 labor + 5 parts = 8005; 8005 x 1.1 = 8805.5
    priced = price_invoice(priority=Priority.URGENT, labor=[labor(5000)], parts=[part(1, 5)])
    assert priced.total_cents == 8806


def test_urgency_on_an_empty_job_is_still_nothing():
    priced = price_invoice(priority=Priority.URGENT, labor=[], parts=[])
    assert priced.total_cents == 0


def test_urgency_stacks_on_top_of_a_weekend_line():
    priced = price_invoice(
        priority=Priority.URGENT, labor=[labor(5000, minutes=120, day=SATURDAY)], parts=[]
    )
    assert priced.labor_cents == 18400
    # 18400 x 1.1 = 20240
    assert priced.total_cents == 20240
