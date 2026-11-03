import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from records.models import InvoiceRecord
from records.services.appointments import create_appointment
from records.services.customers import create_customer
from records.services.inventory import add_job_part, adjust_stock, create_part
from records.services.jobs import create_job, transition_job
from records.services.technicians import create_technician

pytestmark = pytest.mark.django_db


@pytest.fixture
def browser(db):
    user = get_user_model().objects.create_user("casey@acme-dispatch.example", "Casey Brandt")
    client = Client()
    client.force_login(user)
    return client


@pytest.fixture
def completed_job(db):
    customer = create_customer({"name": "Harbor Light Bakery", "service_address": "18 Quay St"})
    job = create_job(
        {"customer_id": customer.pk, "title": "Furnace not igniting", "priority": "urgent"}
    )
    dana = create_technician({"name": "Dana Reyes", "hourly_cost_cents": 8000})
    create_appointment(
        {
            "job_id": job.pk,
            "technician_id": dana.pk,
            "scheduled_start": "2025-03-12T13:00:00Z",
            "scheduled_end": "2025-03-12T14:30:00Z",
        }
    )
    igniter = create_part(
        {
            "sku": "IGN-4420",
            "name": "Hot surface igniter",
            "unit_cost_cents": 850,
            "unit_price_cents": 1299,
        }
    )
    adjust_stock(igniter, 10)
    add_job_part(job, {"part_id": igniter.pk, "quantity": 3})
    for target in ("scheduled", "in_progress", "completed"):
        transition_job(job, target)
    return job


def test_the_button_appears_only_on_completed_jobs(browser, completed_job):
    body = browser.get(f"/jobs/{completed_job.pk}").content.decode()
    assert "Invoice this job" in body


def test_invoicing_from_the_button_lands_on_the_record(browser, completed_job):
    response = browser.post(f"/jobs/{completed_job.pk}/invoice")
    record = InvoiceRecord.objects.get()
    assert response.status_code == 302
    assert response.url == f"/invoices/{record.pk}"
    assert record.total_cents == 25407
    completed_job.refresh_from_db()
    assert completed_job.status == "invoiced"


def test_the_detail_renders_the_frozen_lines(browser, completed_job):
    browser.post(f"/jobs/{completed_job.pk}/invoice")
    record = InvoiceRecord.objects.get()
    body = browser.get(f"/invoices/{record.pk}").content.decode()
    assert "Dana Reyes — 1.5h on 2025-03-12" in body
    assert "IGN-4420 — Hot surface igniter" in body
    assert "$254.07" in body
    assert "Urgent uplift" in body


def test_double_invoicing_is_stopped_with_the_message(browser, completed_job):
    browser.post(f"/jobs/{completed_job.pk}/invoice")
    response = browser.post(f"/jobs/{completed_job.pk}/invoice", follow=True)
    assert "job is already invoiced" in response.content.decode()
    assert InvoiceRecord.objects.count() == 1


def test_the_list_shows_totals(browser, completed_job):
    browser.post(f"/jobs/{completed_job.pk}/invoice")
    body = browser.get("/invoices/").content.decode()
    assert "$254.07" in body
    assert "Harbor Light Bakery" in body


def test_the_empty_state(browser):
    assert b"Nothing billed yet" in browser.get("/invoices/").content


def test_the_job_page_links_to_its_invoice(browser, completed_job):
    browser.post(f"/jobs/{completed_job.pk}/invoice")
    record = InvoiceRecord.objects.get()
    body = browser.get(f"/jobs/{completed_job.pk}").content.decode()
    assert f"/invoices/{record.pk}" in body
