import pytest

from acme_core import ValidationFailed
from acme_core.customers import clean_customer


def full(**overrides):
    data = {
        "name": "Harbor Light Bakery",
        "service_address": "18 Quay St",
        "contact_email": "owner@harborlight.example",
        "phone": "555-0138",
        "notes": "Gate code 4415",
    }
    data.update(overrides)
    return data


def test_a_complete_customer_comes_back_normalized():
    cleaned = clean_customer(**full(name="  Harbor Light Bakery "))
    assert cleaned == full()


def test_only_name_and_address_are_required():
    cleaned = clean_customer(name="Walk-in", service_address="12 Bay Rd")
    assert cleaned["contact_email"] is None
    assert cleaned["phone"] is None
    assert cleaned["notes"] is None


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("name", "", "name must be between 1 and 160 characters"),
        ("name", "x" * 161, "name must be between 1 and 160 characters"),
        ("service_address", "  ", "service address must be between 1 and 240 characters"),
        ("service_address", "x" * 241, "service address must be between 1 and 240 characters"),
        ("contact_email", "not-an-address", "contact email must contain @"),
        ("phone", "12345", "phone must be between 7 and 32 characters"),
        ("notes", "x" * 2001, "notes must be at most 2000 characters"),
    ],
)
def test_each_field_rule(field, value, message):
    with pytest.raises(ValidationFailed) as caught:
        clean_customer(**full(**{field: value}))
    assert caught.value.fields == {field: message}
    assert caught.value.message == message


def test_failures_arrive_together_with_the_first_as_the_headline():
    with pytest.raises(ValidationFailed) as caught:
        clean_customer(**full(name="", phone="123"))
    assert caught.value.message == "name must be between 1 and 160 characters"
    assert set(caught.value.fields) == {"name", "phone"}
