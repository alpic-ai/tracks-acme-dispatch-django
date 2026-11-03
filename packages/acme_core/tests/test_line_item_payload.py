import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from acme_core import LaborItem, PartItem
from acme_core.pricing import labor_line, line_item_payload, part_line, quantity_number


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Decimal("3"), 3),
        (Decimal("2.00"), 2),
        (Decimal("1.5"), 1.5),
        (Decimal("0.25"), 0.25),
        (Decimal("0.3333333333333333333333333333"), 0.3333333333333333),
    ],
)
def test_quantity_number(value, expected):
    result = quantity_number(value)
    assert result == expected
    assert type(result) is type(expected)


@pytest.mark.parametrize(
    ("value", "rendered"),
    [
        (Decimal("3"), "3"),
        (Decimal("1.5"), "1.5"),
        (Decimal("2.00"), "2"),
        (Decimal("0.3333333333333333333333333333"), "0.3333333333333333"),
    ],
)
def test_the_json_token_is_a_bare_number(value, rendered):
    assert json.dumps(quantity_number(value)) == rendered


def test_a_labor_payload_reads_like_the_contract_example():
    item = LaborItem(
        appointment_id=31,
        technician_name="Dana Reyes",
        hourly_cost_cents=8000,
        start=datetime(2025, 3, 12, 13, 0, tzinfo=UTC),
        end=datetime(2025, 3, 12, 14, 30, tzinfo=UTC),
    )
    payload = line_item_payload(labor_line(item))
    assert payload == {
        "kind": "labor",
        "description": "Dana Reyes — 1.5h on 2025-03-12",
        "quantity": 1.5,
        "unit_cents": 8000,
        "amount_cents": 19200,
        "weekend": False,
    }
    assert list(payload) == [
        "kind",
        "description",
        "quantity",
        "unit_cents",
        "amount_cents",
        "weekend",
    ]


def test_a_part_payload_keeps_an_integer_quantity():
    item = PartItem(
        job_part_id=18,
        sku="IGN-4420",
        name="Hot surface igniter",
        quantity=3,
        unit_price_cents=1299,
    )
    payload = line_item_payload(part_line(item))
    assert payload["quantity"] == 3
    assert json.dumps(payload["quantity"]) == "3"
    assert payload["weekend"] is False
