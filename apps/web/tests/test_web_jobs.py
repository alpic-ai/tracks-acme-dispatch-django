import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from acme_core import JobStatus
from records.models import Job
from records.services.appointments import create_appointment
from records.services.customers import create_customer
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
def bakery(db):
    return create_customer({"name": "Harbor Light Bakery", "service_address": "18 Quay St"})


@pytest.fixture
def job(bakery):
    return create_job(
        {"customer_id": bakery.pk, "title": "Furnace not igniting", "priority": "urgent"}
    )


def book(job):
    technician = create_technician({"name": "Dana Reyes", "hourly_cost_cents": 8000})
    return create_appointment(
        {
            "job_id": job.pk,
            "technician_id": technician.pk,
            "scheduled_start": "2025-03-12T13:00:00Z",
            "scheduled_end": "2025-03-12T14:30:00Z",
        }
    )


def test_the_list_filters_by_status_tab(browser, bakery, job):
    other = create_job({"customer_id": bakery.pk, "title": "Second job"})
    book(other)
    transition_job(other, "scheduled")
    all_jobs = browser.get("/jobs/").content.decode()
    assert "Furnace not igniting" in all_jobs
    assert "Second job" in all_jobs
    scheduled = browser.get("/jobs/", {"status": "scheduled"}).content.decode()
    assert "Second job" in scheduled
    assert "Furnace not igniting" not in scheduled


def test_the_search_and_priority_filters(browser, bakery, job):
    create_job({"customer_id": bakery.pk, "title": "Boiler service"})
    narrowed = browser.get("/jobs/", {"q": "furnace"}).content.decode()
    assert "Furnace not igniting" in narrowed
    assert "Boiler service" not in narrowed
    urgent = browser.get("/jobs/", {"priority": "urgent"}).content.decode()
    assert "Furnace not igniting" in urgent
    assert "Boiler service" not in urgent


def test_opening_a_job_from_the_form(browser, bakery):
    response = browser.post(
        "/jobs/new",
        {
            "customer_id": bakery.pk,
            "title": "Walk-in cooler icing over",
            "description": "",
            "priority": "normal",
        },
    )
    assert response.status_code == 302
    job = Job.objects.get()
    assert job.status == JobStatus.REQUESTED


def test_a_missing_customer_choice_is_a_field_error(browser):
    response = browser.post(
        "/jobs/new",
        {"customer_id": "", "title": "No one", "description": "", "priority": "normal"},
    )
    assert response.status_code == 400
    assert b"must exist" in response.content


def test_the_detail_offers_only_legal_moves(browser, job):
    body = browser.get(f"/jobs/{job.pk}").content.decode()
    assert "Move to scheduled" in body
    assert "Cancel job" in body
    assert "Move to completed" not in body
    assert "Move to invoiced" not in body


def test_transitions_from_the_buttons(browser, job):
    book(job)
    response = browser.post(f"/jobs/{job.pk}/transition", {"status": "scheduled"})
    assert response.status_code == 302
    job.refresh_from_db()
    assert job.status == JobStatus.SCHEDULED


def test_an_illegal_move_lands_back_with_the_message(browser, job):
    response = browser.post(f"/jobs/{job.pk}/transition", {"status": "completed"}, follow=True)
    assert "cannot move a job from requested to completed" in response.content.decode()
    job.refresh_from_db()
    assert job.status == JobStatus.REQUESTED


def test_scheduling_without_an_appointment_explains_itself(browser, job):
    response = browser.post(f"/jobs/{job.pk}/transition", {"status": "scheduled"}, follow=True)
    assert "a job needs an appointment before it can be scheduled" in response.content.decode()


def test_editing_keeps_the_status(browser, job):
    response = browser.post(
        f"/jobs/{job.pk}/edit",
        {
            "customer_id": job.customer_id,
            "title": "Furnace not igniting",
            "description": "Pilot light out",
            "priority": "low",
        },
    )
    assert response.status_code == 302
    job.refresh_from_db()
    assert job.priority == "low"
    assert job.status == JobStatus.REQUESTED


def test_deleting_a_requested_job(browser, job):
    assert browser.post(f"/jobs/{job.pk}/delete").status_code == 302
    assert Job.objects.count() == 0
