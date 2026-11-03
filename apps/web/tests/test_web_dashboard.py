import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone

from records.services.appointments import create_appointment
from records.services.customers import create_customer
from records.services.jobs import create_job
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


def test_the_board_cells_link_to_the_filtered_list(browser, bakery):
    create_job({"customer_id": bakery.pk, "title": "Furnace not igniting"})
    body = browser.get("/").content.decode()
    assert "/jobs/?status=requested" in body


def test_urgent_open_work_is_pinned(browser, bakery):
    create_job(
        {"customer_id": bakery.pk, "title": "No heat at the clinic", "priority": "urgent"}
    )
    create_job({"customer_id": bakery.pk, "title": "Routine filter swap", "priority": "low"})
    body = browser.get("/").content.decode()
    assert "Open urgent work" in body
    assert "No heat at the clinic" in body


def test_the_week_ahead_lists_only_near_appointments(browser, bakery):
    job = create_job({"customer_id": bakery.pk, "title": "Furnace not igniting"})
    dana = create_technician({"name": "Dana Reyes", "hourly_cost_cents": 8000})
    now = timezone.now().replace(microsecond=0)
    create_appointment(
        {
            "job_id": job.pk,
            "technician_id": dana.pk,
            "scheduled_start": (now + timezone.timedelta(days=2)).isoformat(),
            "scheduled_end": (now + timezone.timedelta(days=2, hours=2)).isoformat(),
        }
    )
    create_appointment(
        {
            "job_id": job.pk,
            "technician_id": dana.pk,
            "scheduled_start": (now + timezone.timedelta(days=30)).isoformat(),
            "scheduled_end": (now + timezone.timedelta(days=30, hours=2)).isoformat(),
        }
    )
    body = browser.get("/").content.decode()
    assert body.count("Dana Reyes") == 1
