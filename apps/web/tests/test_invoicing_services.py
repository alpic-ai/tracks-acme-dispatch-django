import pytest

from acme_core import InvalidTransition, JobStatus, ValidationFailed
from records.models import InvoiceRecord
from records.services.appointments import create_appointment
from records.services.customers import create_customer
from records.services.inventory import add_job_part, adjust_stock, create_part
from records.services.invoicing import invoice_job
from records.services.jobs import create_job, delete_job, transition_job

pytestmark = pytest.mark.django_db


@pytest.fixture
def customer():
    return create_customer({"name": "Harbor Light Bakery", "service_address": "18 Quay St"})


def completed_job(customer, *, priority="normal", with_part=True):
    from records.services.technicians import create_technician

    job = create_job(
        {"customer_id": customer.pk, "title": "Furnace not igniting", "priority": priority}
    )
    technician = create_technician({"name": "Dana Reyes", "hourly_cost_cents": 8000})
    create_appointment(
        {
            "job_id": job.pk,
            "technician_id": technician.pk,
            "scheduled_start": "2025-03-12T13:00:00Z",
            "scheduled_end": "2025-03-12T14:30:00Z",
        }
    )
    if with_part:
        part = create_part(
            {
                "sku": "IGN-4420",
                "name": "Hot surface igniter",
                "unit_cost_cents": 850,
                "unit_price_cents": 1299,
            }
        )
        adjust_stock(part, 10)
        add_job_part(job, {"part_id": part.pk, "quantity": 3})
    for target in ("scheduled", "in_progress", "completed"):
        transition_job(job, target)
    return job


def test_the_conformance_case_4_shape_prices_to_25407(customer):
    job = completed_job(customer, priority="urgent")
    record = invoice_job(job)
    assert record.labor_cents == 19200
    assert record.parts_cents == 3897
    assert record.total_cents == 25407
    assert record.line_items == [
        {
            "kind": "labor",
            "description": "Dana Reyes — 1.5h on 2025-03-12",
            "quantity": 1.5,
            "unit_cents": 8000,
            "amount_cents": 19200,
            "weekend": False,
        },
        {
            "kind": "part",
            "description": "IGN-4420 — Hot surface igniter",
            "quantity": 3,
            "unit_cents": 1299,
            "amount_cents": 3897,
            "weekend": False,
        },
    ]


def test_invoicing_moves_the_job_in_the_same_transaction(customer):
    job = completed_job(customer)
    invoice_job(job)
    job.refresh_from_db()
    assert job.status == JobStatus.INVOICED


def test_the_snapshot_survives_later_rate_changes(customer):
    job = completed_job(customer)
    record = invoice_job(job)
    technician = job.appointments.first().technician
    technician.hourly_cost_cents = 9999
    technician.save()
    record.refresh_from_db()
    assert record.labor_cents == 19200


def test_only_a_completed_job_can_be_invoiced(customer):
    job = create_job({"customer_id": customer.pk, "title": "New request"})
    with pytest.raises(InvalidTransition) as caught:
        invoice_job(job)
    assert caught.value.message == "only a completed job can be invoiced"
    assert InvoiceRecord.objects.count() == 0


def test_a_second_invoice_is_a_validation_error_not_a_transition_error(customer):
    job = completed_job(customer)
    invoice_job(job)
    job.refresh_from_db()
    with pytest.raises(ValidationFailed, match="job is already invoiced"):
        invoice_job(job)
    assert InvoiceRecord.objects.count() == 1


def test_an_invoiced_job_cannot_be_deleted_even_at_the_service_layer(customer):
    job = completed_job(customer)
    invoice_job(job)
    job.refresh_from_db()
    with pytest.raises(ValidationFailed, match="an invoiced job cannot be deleted"):
        delete_job(job)


def test_a_labor_only_job_bills_no_parts(customer):
    job = completed_job(customer, with_part=False)
    record = invoice_job(job)
    assert record.parts_cents == 0
    assert record.total_cents == record.labor_cents == 19200
    assert [line["kind"] for line in record.line_items] == ["labor"]
