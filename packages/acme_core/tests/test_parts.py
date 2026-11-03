import pytest

from acme_core import ValidationFailed
from acme_core.parts import clean_part, clean_sku


class TestCleanSku:
    @pytest.mark.parametrize("sku", ["IGN-4420", "A", "40-AMP-BREAKER", "X" * 40])
    def test_the_catalog_shapes_pass(self, sku):
        assert clean_sku(sku) == sku

    @pytest.mark.parametrize("sku", ["ign-4420", "IGN 4420", "IGN_4420", "IGNITÉR"])
    def test_anything_outside_the_charset_is_refused(self, sku):
        with pytest.raises(ValidationFailed) as caught:
            clean_sku(sku)
        assert (
            caught.value.message
            == "sku must contain only upper-case letters, digits, and dashes"
        )

    def test_length_is_checked_before_the_charset(self):
        with pytest.raises(ValidationFailed) as caught:
            clean_sku("x" * 41)
        assert caught.value.message == "sku must be between 1 and 40 characters"


class TestCleanPart:
    def test_a_complete_part(self):
        cleaned = clean_part(
            sku="IGN-4420",
            name=" Hot surface igniter ",
            unit_cost_cents=850,
            unit_price_cents=1299,
        )
        assert cleaned == {
            "sku": "IGN-4420",
            "name": "Hot surface igniter",
            "unit_cost_cents": 850,
            "unit_price_cents": 1299,
        }

    def test_price_matching_cost_is_allowed(self):
        cleaned = clean_part(
            sku="FLT-1601", name="Filter", unit_cost_cents=400, unit_price_cents=400
        )
        assert cleaned["unit_price_cents"] == 400

    def test_price_below_cost_is_refused(self):
        with pytest.raises(ValidationFailed) as caught:
            clean_part(sku="FLT-1601", name="Filter", unit_cost_cents=500, unit_price_cents=499)
        assert caught.value.message == "unit price cannot be below unit cost"
        assert caught.value.fields == {
            "unit_price_cents": "unit price cannot be below unit cost"
        }

    @pytest.mark.parametrize(
        ("field", "value", "message"),
        [
            ("sku", "", "sku must be between 1 and 40 characters"),
            ("name", "x" * 161, "name must be between 1 and 160 characters"),
            ("unit_cost_cents", -1, "unit cost must be greater than zero"),
            ("unit_price_cents", 12.99, "unit price must be an integer"),
        ],
    )
    def test_each_field_rule(self, field, value, message):
        data = {
            "sku": "IGN-4420",
            "name": "Hot surface igniter",
            "unit_cost_cents": 850,
            "unit_price_cents": 1299,
        }
        data[field] = value
        with pytest.raises(ValidationFailed) as caught:
            clean_part(**data)
        assert caught.value.fields == {field: message}

    def test_the_margin_rule_stays_quiet_while_either_price_is_invalid(self):
        with pytest.raises(ValidationFailed) as caught:
            clean_part(sku="IGN-4420", name="Igniter", unit_cost_cents=0, unit_price_cents=1)
        assert caught.value.fields == {"unit_cost_cents": "unit cost must be greater than zero"}
