import pytest

from records.models import JobPart, StockLevel
from records.services.customers import create_customer
from records.services.inventory import adjust_stock, create_part
from records.services.jobs import create_job

pytestmark = pytest.mark.django_db


@pytest.fixture
def job(db):
    customer = create_customer({"name": "Harbor Light Bakery", "service_address": "18 Quay St"})
    return create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})


@pytest.fixture
def igniter(db):
    part = create_part(
        {
            "sku": "IGN-4420",
            "name": "Hot surface igniter",
            "unit_cost_cents": 850,
            "unit_price_cents": 1299,
        }
    )
    adjust_stock(part, 10)
    return part


def on_hand(part):
    return StockLevel.objects.get(part=part).quantity_on_hand


def test_recording_a_part_returns_201_and_decrements_stock(api, job, igniter):
    response = api.post(f"/api/v1/jobs/{job.pk}/parts", {"part_id": igniter.pk, "quantity": 3})
    assert response.status_code == 201
    body = response.json()
    assert list(body) == [
        "id",
        "job_id",
        "part_id",
        "quantity",
        "unit_price_cents",
        "created_at",
        "updated_at",
    ]
    assert body["unit_price_cents"] == 1299
    assert on_hand(igniter) == 7


def test_insufficient_stock_is_a_409_and_writes_nothing(api, job, igniter):
    response = api.post(f"/api/v1/jobs/{job.pk}/parts", {"part_id": igniter.pk, "quantity": 11})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "insufficient_stock"
    assert on_hand(igniter) == 10
    assert JobPart.objects.count() == 0


def test_a_missing_part_is_a_400_with_the_field(api, job):
    response = api.post(f"/api/v1/jobs/{job.pk}/parts", {"part_id": 999, "quantity": 1})
    assert response.status_code == 400
    assert response.json()["error"]["fields"] == {"part_id": "must exist"}
    assert response.json()["error"]["message"] == "part_id must exist"


def test_a_missing_job_is_a_404(api, igniter):
    response = api.post("/api/v1/jobs/999/parts", {"part_id": igniter.pk, "quantity": 1})
    assert response.status_code == 404
    assert response.json()["error"]["message"] == "job not found"


def test_zero_quantity_is_a_400(api, job, igniter):
    response = api.post(f"/api/v1/jobs/{job.pk}/parts", {"part_id": igniter.pk, "quantity": 0})
    assert response.status_code == 400
    assert response.json()["error"]["message"] == "quantity must be greater than zero"


def test_delete_returns_the_quantity_to_the_shelf(api, job, igniter):
    created = api.post(
        f"/api/v1/jobs/{job.pk}/parts", {"part_id": igniter.pk, "quantity": 3}
    ).json()
    response = api.delete(f"/api/v1/job-parts/{created['id']}")
    assert response.status_code == 204
    assert on_hand(igniter) == 10


def test_an_invoiced_job_cannot_be_changed(api, job, igniter):
    from records.services.appointments import create_appointment
    from records.services.invoicing import invoice_job
    from records.services.jobs import transition_job
    from records.services.technicians import create_technician

    technician = create_technician({"name": "Dana Reyes", "hourly_cost_cents": 8000})
    create_appointment(
        {
            "job_id": job.pk,
            "technician_id": technician.pk,
            "scheduled_start": "2025-03-12T13:00:00Z",
            "scheduled_end": "2025-03-12T14:30:00Z",
        }
    )
    created = api.post(
        f"/api/v1/jobs/{job.pk}/parts", {"part_id": igniter.pk, "quantity": 3}
    ).json()
    for target in ("scheduled", "in_progress", "completed"):
        transition_job(job, target)
    job.refresh_from_db()
    invoice_job(job)
    response = api.delete(f"/api/v1/job-parts/{created['id']}")
    assert response.status_code == 400
    assert response.json()["error"]["message"] == "an invoiced job cannot be changed"
