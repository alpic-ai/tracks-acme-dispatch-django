import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from acme_core import Priority
from acme_core.pricing import (
    LABOR_MARKUP,
    URGENT_SURCHARGE,
    WEEKEND_SURCHARGE,
    LaborItem,
    PartItem,
    price_invoice,
)

FIXTURE_PATH = Path(__file__).resolve().parents[1] / "testdata" / "pricing-cases.json"

# parse_float keeps the fixture's rates and hours out of binary floats, which is
# the whole point of the exercise.
FIXTURE = json.loads(FIXTURE_PATH.read_text(), parse_float=Decimal)
CASES = FIXTURE["cases"]


def test_the_engine_runs_at_the_rates_the_fixture_declares():
    assert LABOR_MARKUP == FIXTURE["labor_markup"]
    assert WEEKEND_SURCHARGE == FIXTURE["weekend_surcharge"]
    assert URGENT_SURCHARGE == FIXTURE["urgent_surcharge"]


@pytest.mark.parametrize("case", CASES, ids=[f"case-{case['id']}" for case in CASES])
def test_priced_invoice_matches_the_fixture(case):
    labor = [
        LaborItem(
            appointment_id=index + 1,
            technician_name=f"Technician {index + 1}",
            hourly_cost_cents=appointment["technician_hourly_cost_cents"],
            start=datetime.fromisoformat(appointment["start"]),
            end=datetime.fromisoformat(appointment["end"]),
        )
        for index, appointment in enumerate(case["appointments"])
    ]
    parts = [
        PartItem(
            job_part_id=index + 1,
            sku=f"SKU-{index + 1}",
            name=f"Part {index + 1}",
            quantity=entry["quantity"],
            unit_price_cents=entry["unit_price_cents"],
        )
        for index, entry in enumerate(case["parts"])
    ]

    for item, appointment in zip(labor, case["appointments"], strict=True):
        assert item.hours == appointment["hours"]
        assert item.weekend is appointment["weekend"]

    priced = price_invoice(priority=Priority(case["priority"]), labor=labor, parts=parts)
    expected = case["expected"]
    assert priced.labor_cents == expected["labor_cents"]
    assert priced.parts_cents == expected["parts_cents"]
    assert priced.total_cents == expected["total_cents"]


def test_every_case_in_the_file_is_covered():
    assert [case["id"] for case in CASES] == [1, 2, 3, 4, 5, 6]
