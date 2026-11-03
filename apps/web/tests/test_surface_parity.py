"""Two doors, one bill: whichever surface invoices a job, the cents agree."""

import json

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from accounts.models import ApiToken
from records.models import InvoiceRecord
from records.services.appointments import create_appointment
from records.services.customers import create_customer
from records.services.inventory import add_job_part, adjust_stock, create_part
from records.services.jobs import create_job, transition_job
from records.services.technicians import create_technician

pytestmark = pytest.mark.django_db


def case_4_shaped_job(customer_name):
    customer = create_customer({"name": customer_name, "service_address": "18 Quay St"})
    job = create_job(
        {
            "customer_id": customer.pk,
            "title": f"Furnace at {customer_name}",
            "priority": "urgent",
        }
    )
    dana = create_technician({"name": f"Tech for {customer_name}", "hourly_cost_cents": 8000})
    create_appointment(
        {
            "job_id": job.pk,
            "technician_id": dana.pk,
            "scheduled_start": "2025-03-12T13:00:00Z",
            "scheduled_end": "2025-03-12T14:30:00Z",
        }
    )
    part = create_part(
        {
            "sku": f"IGN-{job.pk:04d}",
            "name": "Hot surface igniter",
            "unit_cost_cents": 850,
            "unit_price_cents": 1299,
        }
    )
    adjust_stock(part, 5)
    add_job_part(job, {"part_id": part.pk, "quantity": 3})
    for target in ("scheduled", "in_progress", "completed"):
        transition_job(job, target)
    return job


def test_api_and_web_price_the_same_job_shape_identically():
    user = get_user_model().objects.create_user("casey@acme-dispatch.example", "Casey Brandt")
    _, token = ApiToken.objects.issue(user, "parity")

    first = case_4_shaped_job("Harbor Light Bakery")
    api_response = Client().post(
        f"/api/v1/jobs/{first.pk}/invoice",
        json.dumps({}),
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Bearer {token}",
    )
    assert api_response.status_code == 201

    second = case_4_shaped_job("Quay Street Deli")
    browser = Client()
    browser.force_login(user)
    web_response = browser.post(f"/jobs/{second.pk}/invoice")
    assert web_response.status_code == 302

    first_record, second_record = InvoiceRecord.objects.order_by("id")
    assert first_record.total_cents == second_record.total_cents == 25407
    assert (
        first_record.line_items[0]["amount_cents"]
        == second_record.line_items[0]["amount_cents"]
    )
