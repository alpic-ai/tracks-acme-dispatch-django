import re

from acme_core.errors import ValidationFailed
from acme_core.validation import FieldErrors, clean_positive_int, clean_text

_SKU = re.compile(r"[A-Z0-9-]+")


def clean_sku(value) -> str:
    sku = clean_text(value, label="sku", max_length=40)
    if not _SKU.fullmatch(sku):
        raise ValidationFailed("sku must contain only upper-case letters, digits, and dashes")
    return sku


def clean_part(*, sku, name, unit_cost_cents, unit_price_cents) -> dict:
    errors = FieldErrors()
    cleaned = {
        "sku": errors.collect("sku", clean_sku, sku),
        "name": errors.collect("name", clean_text, name, label="name", max_length=160),
        "unit_cost_cents": errors.collect(
            "unit_cost_cents", clean_positive_int, unit_cost_cents, label="unit cost"
        ),
        "unit_price_cents": errors.collect(
            "unit_price_cents", clean_positive_int, unit_price_cents, label="unit price"
        ),
    }
    price, cost = cleaned["unit_price_cents"], cleaned["unit_cost_cents"]
    if price is not None and cost is not None and price < cost:
        errors.add("unit_price_cents", "unit price cannot be below unit cost")
    errors.check()
    return cleaned
