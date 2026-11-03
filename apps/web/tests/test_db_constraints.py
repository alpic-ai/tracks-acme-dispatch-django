"""The database backstops. Nothing should ever reach them through the services,
which is exactly why they get their own tests: a bug that slips past the rules
must die at the schema, not land in a row."""

import pytest
from django.db import IntegrityError

from records.models import Appointment, JobPart, Part, StockLevel, Technician
from records.services.customers import create_customer
from records.services.jobs import create_job

pytestmark = pytest.mark.django_db


def test_a_free_technician_cannot_be_stored():
    with pytest.raises(IntegrityError):
        Technician.objects.create(name="Free Larry", hourly_cost_cents=0)


def test_a_negative_shelf_cannot_be_stored():
    part = Part.objects.create(sku="X-1", name="X", unit_cost_cents=1, unit_price_cents=1)
    with pytest.raises(IntegrityError):
        StockLevel.objects.create(part=part, quantity_on_hand=-1)


def test_an_underwater_price_cannot_be_stored():
    with pytest.raises(IntegrityError):
        Part.objects.create(sku="X-1", name="X", unit_cost_cents=500, unit_price_cents=499)


def test_a_zero_quantity_job_part_cannot_be_stored():
    customer = create_customer({"name": "Bakery", "service_address": "18 Quay St"})
    job = create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})
    part = Part.objects.create(sku="X-1", name="X", unit_cost_cents=1, unit_price_cents=1)
    with pytest.raises(IntegrityError):
        JobPart.objects.create(job=job, part=part, quantity=0, unit_price_cents=1)


def test_a_backwards_appointment_cannot_be_stored():
    customer = create_customer({"name": "Bakery", "service_address": "18 Quay St"})
    job = create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})
    technician = Technician.objects.create(name="Dana Reyes", hourly_cost_cents=8000)
    with pytest.raises(IntegrityError):
        Appointment.objects.create(
            job=job,
            technician=technician,
            scheduled_start="2025-03-12T14:00:00Z",
            scheduled_end="2025-03-12T13:00:00Z",
        )
