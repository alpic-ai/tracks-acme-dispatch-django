from acme_core.customers import clean_customer
from acme_core.errors import ValidationFailed
from records.models import Customer
from records.services.shared import merged

FIELDS = ("name", "contact_email", "phone", "service_address", "notes")


def create_customer(payload):
    cleaned = clean_customer(**{field: payload.get(field) for field in FIELDS})
    return Customer.objects.create(**cleaned)


def update_customer(customer, payload):
    cleaned = clean_customer(**merged(customer, payload, FIELDS))
    for field, value in cleaned.items():
        setattr(customer, field, value)
    customer.save()
    return customer


def delete_customer(customer):
    if customer.jobs.exists():
        raise ValidationFailed("customer has jobs and cannot be deleted")
    customer.delete()
