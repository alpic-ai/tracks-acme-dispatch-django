import pytest

from acme_core import InsufficientStock, ValidationFailed
from records.models import Part, StockLevel
from records.services.inventory import adjust_stock, create_part, delete_part, update_part

pytestmark = pytest.mark.django_db


def igniter(**overrides):
    payload = {
        "sku": "IGN-4420",
        "name": "Hot surface igniter",
        "unit_cost_cents": 850,
        "unit_price_cents": 1299,
    }
    payload.update(overrides)
    return create_part(payload)


def test_a_part_arrives_with_an_empty_shelf():
    part = igniter()
    assert part.stock_level.quantity_on_hand == 0


def test_skus_are_unique():
    igniter()
    with pytest.raises(ValidationFailed) as caught:
        igniter(name="Duplicate igniter")
    assert caught.value.message == "sku is already in use"
    assert Part.objects.count() == 1


def test_a_rejected_part_leaves_no_stock_row():
    with pytest.raises(ValidationFailed):
        igniter(unit_price_cents=1)
    assert StockLevel.objects.count() == 0


def test_update_reruns_the_margin_rule():
    part = igniter()
    with pytest.raises(ValidationFailed, match="unit price cannot be below unit cost"):
        update_part(part, {"unit_price_cents": 849})
    part.refresh_from_db()
    assert part.unit_price_cents == 1299


def test_update_keeps_its_own_sku():
    part = igniter()
    update_part(part, {"name": "Igniter, hot surface"})
    part.refresh_from_db()
    assert part.name == "Igniter, hot surface"


def test_two_parts_cannot_trade_skus():
    igniter()
    other = igniter(sku="FLT-1601", name="Filter")
    with pytest.raises(ValidationFailed, match="sku is already in use"):
        update_part(other, {"sku": "IGN-4420"})


def test_delete_takes_the_stock_level_along():
    part = igniter()
    delete_part(part)
    assert StockLevel.objects.count() == 0


class TestAdjust:
    def test_a_delivery_raises_the_count(self):
        part = igniter()
        stock = adjust_stock(part, 12)
        assert stock.quantity_on_hand == 12

    def test_a_writeoff_lowers_it(self):
        part = igniter()
        adjust_stock(part, 12)
        stock = adjust_stock(part, -5)
        assert stock.quantity_on_hand == 7

    def test_the_shelf_never_goes_negative(self):
        part = igniter()
        adjust_stock(part, 3)
        with pytest.raises(InsufficientStock, match="not enough stock on hand"):
            adjust_stock(part, -4)
        part.stock_level.refresh_from_db()
        assert part.stock_level.quantity_on_hand == 3

    def test_zero_is_not_an_adjustment(self):
        part = igniter()
        with pytest.raises(ValidationFailed, match="delta must not be zero"):
            adjust_stock(part, 0)

    @pytest.mark.parametrize("delta", ["5", 2.5, None, True])
    def test_the_delta_must_be_an_integer(self, delta):
        part = igniter()
        with pytest.raises(ValidationFailed, match="delta must be an integer"):
            adjust_stock(part, delta)
