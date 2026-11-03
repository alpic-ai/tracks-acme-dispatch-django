import pytest

from acme_core import JobStatus, Priority, ValidationFailed
from records.models import Job
from records.services.customers import create_customer, delete_customer
from records.services.jobs import create_job, delete_job, update_job

pytestmark = pytest.mark.django_db


@pytest.fixture
def customer():
    return create_customer({"name": "Harbor Light Bakery", "service_address": "18 Quay St"})


def test_a_new_job_starts_requested(customer):
    job = create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})
    assert job.status == JobStatus.REQUESTED
    assert job.priority == Priority.NORMAL


def test_status_in_the_body_is_ignored(customer):
    job = create_job(
        {"customer_id": customer.pk, "title": "Furnace not igniting", "status": "completed"}
    )
    assert job.status == JobStatus.REQUESTED


@pytest.mark.parametrize("customer_id", [999, None, "1", True])
def test_the_customer_must_exist(customer_id):
    with pytest.raises(ValidationFailed) as caught:
        create_job({"customer_id": customer_id, "title": "Furnace not igniting"})
    assert caught.value.message == "customer_id must exist"
    assert caught.value.fields == {"customer_id": "must exist"}


def test_update_keeps_the_status_untouched(customer):
    job = create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})
    update_job(job, {"priority": "urgent", "status": "cancelled"})
    job.refresh_from_db()
    assert job.priority == Priority.URGENT
    assert job.status == JobStatus.REQUESTED


def test_update_can_move_a_job_to_another_customer(customer):
    other = create_customer({"name": "Quay Deli", "service_address": "2 Quay St"})
    job = create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})
    update_job(job, {"customer_id": other.pk})
    job.refresh_from_db()
    assert job.customer_id == other.pk


def test_an_invoiced_job_cannot_be_deleted(customer):
    job = create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})
    Job.objects.filter(pk=job.pk).update(status=JobStatus.INVOICED)
    job.refresh_from_db()
    with pytest.raises(ValidationFailed, match="an invoiced job cannot be deleted"):
        delete_job(job)


def test_any_other_job_deletes_cleanly(customer):
    job = create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})
    delete_job(job)
    assert Job.objects.count() == 0


def test_a_customer_with_jobs_cannot_be_deleted(customer):
    create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})
    with pytest.raises(ValidationFailed, match="customer has jobs and cannot be deleted"):
        delete_customer(customer)
