"""End-to-end pass over the seed dataset, the way an integration would see it."""

import pytest

from records import seeds
from records.models import Job

pytestmark = pytest.mark.django_db


@pytest.fixture(name="client")
def seeded_client(make_client):
    seeds.load()
    return make_client(token=seeds.DEV_API_TOKEN)


def test_the_dev_token_from_the_seed_authenticates(client):
    assert client.get("/api/v1/customers").json()["total"] == 20


def test_the_job_board_counts(client):
    for status, expected in [
        ("requested", 8),
        ("scheduled", 8),
        ("in_progress", 6),
        ("completed", 6),
        ("invoiced", 7),
        ("cancelled", 5),
    ]:
        assert client.get("/api/v1/jobs", {"status": status}).json()["total"] == expected
    assert client.get("/api/v1/jobs").json()["total"] == 40


def test_invoicing_the_case_4_shaped_job_returns_25407(client):
    job = Job.objects.get(title="Furnace igniter replacement")
    response = client.post(f"/api/v1/jobs/{job.pk}/invoice")
    assert response.status_code == 201
    assert response.json()["total_cents"] == 25407


def test_the_seeded_invoices_ride_out_intact(client):
    body = client.get("/api/v1/invoice-records").json()
    assert body["total"] == 7
    bakery_invoice = next(
        item
        for item in body["items"]
        if item["line_items"][0]["description"].startswith("Dana Reyes")
        and item["total_cents"] == 25407
    )
    assert bakery_invoice["labor_cents"] == 19200
    assert bakery_invoice["parts_cents"] == 3897


def test_stock_reflects_the_seeded_consumption(client):
    body = client.get("/api/v1/stock-levels").json()
    by_sku = {item["part"]["sku"]: item["quantity_on_hand"] for item in body["items"]}
    assert by_sku["IGN-4420"] == 8
    assert by_sku["CAP-3545"] == 22


def test_the_benched_technician_shows_in_the_filter(client):
    body = client.get("/api/v1/technicians", {"is_active": "false"}).json()
    assert [item["name"] for item in body["items"]] == ["Carla Mendes"]
