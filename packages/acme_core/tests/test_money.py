from decimal import Decimal

import pytest

from acme_core.money import round_cents


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        ("0", 0),
        ("0.4", 0),
        ("0.5", 1),
        ("0.6", 1),
        ("1.5", 2),
        ("2.5", 3),
        ("2666.4", 2666),
        ("2666.5", 2667),
        ("25406.7", 25407),
        ("18399.9999", 18400),
        ("-0.5", -1),
        ("-1.5", -2),
        ("-2.5", -3),
        ("-2666.4", -2666),
    ],
)
def test_rounds_halves_away_from_zero(amount, expected):
    assert round_cents(Decimal(amount)) == expected


@pytest.mark.parametrize("value", ["0.5", "2.5", "-0.5", "-2.5"])
def test_disagrees_with_bankers_rounding_on_exact_halves(value):
    amount = Decimal(value)
    assert round_cents(amount) != round(amount)


def test_accepts_a_whole_number_unchanged():
    assert round_cents(19200) == 19200
    assert round_cents(Decimal(19200)) == 19200


def test_returns_an_int_not_a_decimal():
    assert type(round_cents(Decimal("1.5"))) is int
