import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from records.models import StockAdjustment
from records.services.customers import create_customer
from records.services.inventory import (
    add_job_part,
    adjust_stock,
    create_part,
    remove_job_part,
)
from records.services.jobs import create_job, delete_job

pytestmark = pytest.mark.django_db


@pytest.fixture
def igniter(db):
    return create_part(
        {
            "sku": "IGN-4420",
            "name": "Hot surface igniter",
            "unit_cost_cents": 850,
            "unit_price_cents": 1299,
        }
    )


@pytest.fixture
def job(db):
    customer = create_customer({"name": "Bakery", "service_address": "18 Quay St"})
    return create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})


def notes(part):
    return list(
        StockAdjustment.objects.filter(stock_level__part=part).values_list("delta", "note")
    )


def test_every_door_onto_the_shelf_leaves_a_row(igniter, job):
    adjust_stock(igniter, 10)
    job_part = add_job_part(job, {"part_id": igniter.pk, "quantity": 3})
    remove_job_part(job_part)
    assert notes(igniter) == [
        (10, "manual adjustment"),
        (-3, f"used on job #{job.pk}"),
        (3, f"returned from job #{job.pk}"),
    ]


def test_a_rejected_adjustment_leaves_no_row(igniter):
    adjust_stock(igniter, 2)
    with pytest.raises(Exception, match="not enough stock"):
        adjust_stock(igniter, -5)
    assert len(notes(igniter)) == 1


def test_deleting_a_job_writes_the_return(igniter, job):
    adjust_stock(igniter, 10)
    add_job_part(job, {"part_id": igniter.pk, "quantity": 4})
    job_id = job.pk
    delete_job(job)
    assert notes(igniter)[-1] == (4, f"job #{job_id} deleted")


def test_the_trail_sums_to_the_shelf(igniter, job):
    adjust_stock(igniter, 10)
    add_job_part(job, {"part_id": igniter.pk, "quantity": 3})
    adjust_stock(igniter, -2, note="damaged in the van")
    total = sum(delta for delta, _ in notes(igniter))
    igniter.stock_level.refresh_from_db()
    assert total == igniter.stock_level.quantity_on_hand == 5


def test_the_trail_shows_on_the_part_page(igniter):
    adjust_stock(igniter, 10)
    user = get_user_model().objects.create_user("casey@acme-dispatch.example", "Casey Brandt")
    client = Client()
    client.force_login(user)
    body = client.get(f"/parts/{igniter.pk}").content.decode()
    assert "Stock history" in body
    assert "manual adjustment" in body
