import pytest

from acme_core import InsufficientStock, ValidationFailed
from acme_core.stock import adjust, consume, release


@pytest.mark.parametrize(
    ("on_hand", "delta", "expected"),
    [
        (0, 5, 5),
        (5, -5, 0),
        (5, -1, 4),
        (12, 8, 20),
        (1, -1, 0),
        (0, 1, 1),
    ],
)
def test_an_adjustment_returns_the_new_quantity(on_hand, delta, expected):
    assert adjust(on_hand, delta) == expected


@pytest.mark.parametrize(("on_hand", "delta"), [(0, -1), (3, -4), (10, -11), (0, -100)])
def test_going_below_zero_is_refused(on_hand, delta):
    with pytest.raises(InsufficientStock) as caught:
        adjust(on_hand, delta)
    assert caught.value.message == "not enough stock on hand"
    assert caught.value.code == "insufficient_stock"


def test_a_zero_delta_is_a_validation_error():
    with pytest.raises(ValidationFailed) as caught:
        adjust(4, 0)
    assert caught.value.message == "delta must not be zero"
    assert caught.value.code == "validation_failed"


def test_draining_the_shelf_exactly_is_allowed():
    assert adjust(3, -3) == 0


@pytest.mark.parametrize(
    ("on_hand", "quantity", "expected"), [(10, 3, 7), (3, 3, 0), (1, 1, 0)]
)
def test_recording_a_part_takes_it_off_the_shelf(on_hand, quantity, expected):
    assert consume(on_hand, quantity) == expected


def test_consuming_more_than_is_on_hand_is_refused():
    with pytest.raises(InsufficientStock, match="not enough stock on hand"):
        consume(2, 3)


def test_removing_a_job_part_puts_the_quantity_back():
    assert release(7, 3) == 10


@pytest.mark.parametrize("quantity", [0, -1, -8])
def test_a_job_part_quantity_must_be_positive(quantity):
    for call in (consume, release):
        with pytest.raises(ValidationFailed) as caught:
            call(10, quantity)
        assert caught.value.message == "quantity must be greater than zero"


def test_consuming_the_last_unit_on_hand_is_allowed():
    assert consume(5, 5) == 0
    with pytest.raises(InsufficientStock):
        consume(5, 6)
