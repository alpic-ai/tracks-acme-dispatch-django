import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from records.models import Appointment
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
def job(db):
    customer = create_customer({"name": "Harbor Light Bakery", "service_address": "18 Quay St"})
    return create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})


@pytest.fixture
def dana(db):
    return create_technician({"name": "Dana Reyes", "hourly_cost_cents": 8000})


def form_data(dana, start="2025-03-12T13:00", end="2025-03-12T14:30", **extra):
    data = {
        "technician_id": dana.pk,
        "scheduled_start": start,
        "scheduled_end": end,
        "completion_notes": "",
    }
    data.update(extra)
    return data


def test_booking_from_the_job_page(browser, job, dana):
    response = browser.post(f"/jobs/{job.pk}/appointments/new", form_data(dana))
    assert response.status_code == 302
    appointment = Appointment.objects.get()
    assert appointment.scheduled_start.isoformat() == "2025-03-12T13:00:00+00:00"
    assert appointment.job_id == job.pk


def test_the_conflict_error_surfaces_on_the_form(browser, job, dana):
    browser.post(f"/jobs/{job.pk}/appointments/new", form_data(dana))
    response = browser.post(
        f"/jobs/{job.pk}/appointments/new",
        form_data(dana, start="2025-03-12T14:00", end="2025-03-12T15:00"),
    )
    assert response.status_code == 400
    assert b"technician is already booked for that time" in response.content
    assert Appointment.objects.count() == 1


def test_a_backwards_window_surfaces_too(browser, job, dana):
    response = browser.post(
        f"/jobs/{job.pk}/appointments/new",
        form_data(dana, start="2025-03-12T15:00", end="2025-03-12T14:00"),
    )
    assert b"appointment must end after it starts" in response.content


def test_only_active_technicians_are_offered(browser, job, dana):
    from records.services.technicians import update_technician

    benched = create_technician({"name": "Carla Mendes", "hourly_cost_cents": 6800})
    update_technician(benched, {"is_active": False})
    body = browser.get(f"/jobs/{job.pk}/appointments/new").content.decode()
    assert "Dana Reyes" in body
    assert "Carla Mendes" not in body


def test_reschedule_prefills_and_saves(browser, job, dana):
    appointment = create_appointment(
        {
            "job_id": job.pk,
            "technician_id": dana.pk,
            "scheduled_start": "2025-03-12T13:00:00Z",
            "scheduled_end": "2025-03-12T14:30:00Z",
        }
    )
    body = browser.get(f"/appointments/{appointment.pk}/edit").content.decode()
    assert 'value="2025-03-12T13:00"' in body
    response = browser.post(
        f"/appointments/{appointment.pk}/edit",
        form_data(dana, start="2025-03-12T13:30", end="2025-03-12T15:00"),
    )
    assert response.status_code == 302
    appointment.refresh_from_db()
    assert appointment.scheduled_start.isoformat() == "2025-03-12T13:30:00+00:00"


def test_removing_an_appointment(browser, job, dana):
    appointment = create_appointment(
        {
            "job_id": job.pk,
            "technician_id": dana.pk,
            "scheduled_start": "2025-03-12T13:00:00Z",
            "scheduled_end": "2025-03-12T14:30:00Z",
        }
    )
    response = browser.post(f"/appointments/{appointment.pk}/delete")
    assert response.status_code == 302
    assert Appointment.objects.count() == 0


def test_the_book_button_hides_on_closed_jobs(browser, job, dana):
    from records.services.jobs import transition_job

    transition_job(job, "cancelled")
    body = browser.get(f"/jobs/{job.pk}").content.decode()
    assert "Book appointment" not in body
