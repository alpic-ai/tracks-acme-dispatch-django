import pytest

from acme_core import ValidationFailed
from records.models import Customer
from records.services.customers import create_customer, delete_customer, update_customer

pytestmark = pytest.mark.django_db


def test_create_stores_the_normalized_fields():
    customer = create_customer(
        {
            "name": "  Harbor Light Bakery ",
            "service_address": "18 Quay St",
            "phone": "555-0138",
        }
    )
    customer.refresh_from_db()
    assert customer.name == "Harbor Light Bakery"
    assert customer.contact_email is None
    assert customer.notes is None


def test_create_rejects_bad_fields_without_writing():
    with pytest.raises(ValidationFailed) as caught:
        create_customer({"name": "", "service_address": "18 Quay St"})
    assert caught.value.fields == {"name": "name must be between 1 and 160 characters"}
    assert Customer.objects.count() == 0


def test_unknown_keys_are_ignored():
    customer = create_customer(
        {"name": "Walk-in", "service_address": "12 Bay Rd", "vip": True, "id": 99}
    )
    assert customer.pk != 99


def test_update_changes_only_the_keys_sent():
    customer = create_customer(
        {"name": "Walk-in", "service_address": "12 Bay Rd", "notes": "Gate code 4415"}
    )
    update_customer(customer, {"phone": "555-0100"})
    customer.refresh_from_db()
    assert customer.phone == "555-0100"
    assert customer.notes == "Gate code 4415"


def test_update_with_an_explicit_null_clears_a_nullable_field():
    customer = create_customer(
        {"name": "Walk-in", "service_address": "12 Bay Rd", "notes": "Gate code 4415"}
    )
    update_customer(customer, {"notes": None})
    customer.refresh_from_db()
    assert customer.notes is None


def test_update_cannot_null_a_required_field():
    customer = create_customer({"name": "Walk-in", "service_address": "12 Bay Rd"})
    with pytest.raises(ValidationFailed, match="name must be a string"):
        update_customer(customer, {"name": None})


def test_delete_removes_the_row():
    customer = create_customer({"name": "Walk-in", "service_address": "12 Bay Rd"})
    delete_customer(customer)
    assert Customer.objects.count() == 0
