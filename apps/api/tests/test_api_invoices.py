import pytest

from acme_core import JobStatus
from records.models import InvoiceRecord
from records.services.appointments import create_appointment
from records.services.customers import create_customer
from records.services.inventory import add_job_part, adjust_stock, create_part
from records.services.jobs import create_job, transition_job
from records.services.technicians import create_technician

pytestmark = pytest.mark.django_db


@pytest.fixture
def bakery(db):
    return create_customer({"name": "Harbor Light Bakery", "service_address": "18 Quay St"})


@pytest.fixture
def case_4_job(bakery):
    """The exact shape of conformance case 4: 1.5h at 8000c/h plus 3 x 1299, urgent."""
    job = create_job(
        {"customer_id": bakery.pk, "title": "Furnace not igniting", "priority": "urgent"}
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


def test_invoicing_case_4_returns_25407(api, case_4_job):
    response = api.post(f"/api/v1/jobs/{case_4_job.pk}/invoice")
    assert response.status_code == 201
    body = response.json()
    assert body["labor_cents"] == 19200
    assert body["parts_cents"] == 3897
    assert body["total_cents"] == 25407
    assert body["line_items"] == [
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
    assert list(body) == [
        "id",
        "job_id",
        "labor_cents",
        "parts_cents",
        "total_cents",
        "line_items",
        "created_at",
        "updated_at",
    ]


def test_the_quantity_tokens_are_bare_numbers(api, case_4_job):
    raw = api.post(f"/api/v1/jobs/{case_4_job.pk}/invoice").content.decode()
    assert '"quantity":1.5' in raw
    assert '"quantity":3' in raw
    assert '"quantity":"' not in raw


def test_invoicing_moves_the_job(api, case_4_job):
    api.post(f"/api/v1/jobs/{case_4_job.pk}/invoice")
    body = api.get(f"/api/v1/jobs/{case_4_job.pk}").json()
    assert body["status"] == "invoiced"
    assert body["invoice_record_id"] == InvoiceRecord.objects.get().pk


def test_a_job_that_is_not_completed_is_a_409(api, bakery):
    job = create_job({"customer_id": bakery.pk, "title": "New request"})
    response = api.post(f"/api/v1/jobs/{job.pk}/invoice")
    assert response.status_code == 409
    assert response.json()["error"] == {
        "code": "invalid_transition",
        "message": "only a completed job can be invoiced",
    }


def test_a_second_invoice_is_a_400_not_a_409(api, case_4_job):
    api.post(f"/api/v1/jobs/{case_4_job.pk}/invoice")
    response = api.post(f"/api/v1/jobs/{case_4_job.pk}/invoice")
    assert response.status_code == 400
    assert response.json()["error"] == {
        "code": "validation_failed",
        "message": "job is already invoiced",
    }
    assert InvoiceRecord.objects.count() == 1


def test_the_list_filters_by_job_and_customer(api, case_4_job, bakery):
    api.post(f"/api/v1/jobs/{case_4_job.pk}/invoice")
    assert api.get("/api/v1/invoice-records").json()["total"] == 1
    assert api.get("/api/v1/invoice-records", {"job_id": case_4_job.pk}).json()["total"] == 1
    assert api.get("/api/v1/invoice-records", {"customer_id": bakery.pk}).json()["total"] == 1
    assert api.get("/api/v1/invoice-records", {"customer_id": 999}).json()["total"] == 0


def test_detail_serves_the_stored_snapshot(api, case_4_job):
    created = api.post(f"/api/v1/jobs/{case_4_job.pk}/invoice").json()
    fetched = api.get(f"/api/v1/invoice-records/{created['id']}").json()
    assert fetched == created


def test_records_are_immutable_no_patch_or_delete(api, case_4_job):
    created = api.post(f"/api/v1/jobs/{case_4_job.pk}/invoice").json()
    assert api.patch(f"/api/v1/invoice-records/{created['id']}", {}).status_code == 404
    assert api.delete(f"/api/v1/invoice-records/{created['id']}").status_code == 404
    case_4_job.refresh_from_db()
    assert case_4_job.status == JobStatus.INVOICED
