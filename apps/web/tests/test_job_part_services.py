import pytest

from acme_core import InsufficientStock, JobStatus, ValidationFailed
from records.models import Job, JobPart, StockLevel
from records.services.customers import create_customer
from records.services.inventory import (
    add_job_part,
    adjust_stock,
    create_part,
    delete_part,
    remove_job_part,
)
from records.services.jobs import create_job, delete_job

pytestmark = pytest.mark.django_db


@pytest.fixture
def job():
    customer = create_customer({"name": "Harbor Light Bakery", "service_address": "18 Quay St"})
    return create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})


@pytest.fixture
def part():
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


def test_recording_a_part_decrements_stock_in_step(job, part):
    job_part = add_job_part(job, {"part_id": part.pk, "quantity": 3})
    assert job_part.unit_price_cents == 1299
    assert on_hand(part) == 7


def test_the_captured_price_survives_a_catalog_change(job, part):
    from records.services.inventory import update_part

    job_part = add_job_part(job, {"part_id": part.pk, "quantity": 3})
    update_part(part, {"unit_price_cents": 1499})
    job_part.refresh_from_db()
    assert job_part.unit_price_cents == 1299


def test_insufficient_stock_writes_nothing(job, part):
    with pytest.raises(InsufficientStock):
        add_job_part(job, {"part_id": part.pk, "quantity": 11})
    assert on_hand(part) == 10
    assert JobPart.objects.count() == 0


def test_the_same_part_twice_makes_two_rows(job, part):
    add_job_part(job, {"part_id": part.pk, "quantity": 2})
    add_job_part(job, {"part_id": part.pk, "quantity": 1})
    assert JobPart.objects.filter(job=job, part=part).count() == 2
    assert on_hand(part) == 7


@pytest.mark.parametrize(
    ("quantity", "message"),
    [
        (0, "quantity must be greater than zero"),
        (-2, "quantity must be greater than zero"),
        ("3", "quantity must be an integer"),
        (None, "quantity must be an integer"),
    ],
)
def test_quantity_rules(job, part, quantity, message):
    with pytest.raises(ValidationFailed, match=message):
        add_job_part(job, {"part_id": part.pk, "quantity": quantity})


def test_closed_jobs_take_no_parts(job, part):
    Job.objects.filter(pk=job.pk).update(status=JobStatus.CANCELLED)
    job.refresh_from_db()
    with pytest.raises(ValidationFailed) as caught:
        add_job_part(job, {"part_id": part.pk, "quantity": 1})
    assert caught.value.message == "parts cannot be added to a job that is cancelled"


def test_removal_returns_the_quantity_to_stock(job, part):
    job_part = add_job_part(job, {"part_id": part.pk, "quantity": 3})
    remove_job_part(job_part)
    assert on_hand(part) == 10
    assert JobPart.objects.count() == 0


def test_an_invoiced_job_cannot_be_changed(job, part):
    job_part = add_job_part(job, {"part_id": part.pk, "quantity": 3})
    Job.objects.filter(pk=job.pk).update(status=JobStatus.INVOICED)
    with pytest.raises(ValidationFailed, match="an invoiced job cannot be changed"):
        remove_job_part(JobPart.objects.get(pk=job_part.pk))
    assert on_hand(part) == 7


def test_a_part_on_a_job_cannot_be_deleted(job, part):
    add_job_part(job, {"part_id": part.pk, "quantity": 1})
    with pytest.raises(
        ValidationFailed, match="part has been used on jobs and cannot be deleted"
    ):
        delete_part(part)


def test_deleting_a_job_restocks_its_parts(job, part):
    add_job_part(job, {"part_id": part.pk, "quantity": 4})
    delete_job(job)
    assert on_hand(part) == 10
    assert JobPart.objects.count() == 0
