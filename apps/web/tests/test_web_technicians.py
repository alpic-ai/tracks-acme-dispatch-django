import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from acme_core import Role
from records.models import Technician
from records.services.technicians import create_technician, update_technician

pytestmark = pytest.mark.django_db


@pytest.fixture
def browser(db):
    user = get_user_model().objects.create_user("casey@acme-dispatch.example", "Casey Brandt")
    client = Client()
    client.force_login(user)
    return client


@pytest.fixture
def admin_browser(db):
    user = get_user_model().objects.create_user(
        "morgan@acme-dispatch.example", "Morgan Hale", role=Role.ADMIN
    )
    client = Client()
    client.force_login(user)
    return client


@pytest.fixture
def dana(db):
    return create_technician(
        {"name": "Dana Reyes", "skill_tags": ["hvac"], "hourly_cost_cents": 8000}
    )


def test_the_list_defaults_to_active_people(browser, dana):
    benched = create_technician({"name": "Carla Mendes", "hourly_cost_cents": 6800})
    update_technician(benched, {"is_active": False})
    body = browser.get("/technicians/").content.decode()
    assert "Dana Reyes" in body
    assert "Carla Mendes" not in body
    inactive = browser.get("/technicians/", {"show": "inactive"}).content.decode()
    assert "Carla Mendes" in inactive
    everyone = browser.get("/technicians/", {"show": "all"}).content.decode()
    assert "Dana Reyes" in everyone
    assert "Carla Mendes" in everyone


def test_create_parses_the_comma_separated_tags(browser):
    response = browser.post(
        "/technicians/new",
        {
            "name": "Priti Shah",
            "phone": "",
            "skill_tags": "Electrical, HVAC",
            "hourly_cost_cents": "8500",
        },
    )
    assert response.status_code == 302
    technician = Technician.objects.get()
    assert technician.skill_tags == ["electrical", "hvac"]


def test_a_bad_rate_comes_back_as_a_field_error(browser):
    response = browser.post(
        "/technicians/new",
        {"name": "Priti Shah", "phone": "", "skill_tags": "", "hourly_cost_cents": "free"},
    )
    assert response.status_code == 400
    assert b"hourly cost must be an integer" in response.content


def test_the_edit_form_can_bench_someone(browser, dana):
    response = browser.post(
        f"/technicians/{dana.pk}/edit",
        {"name": "Dana Reyes", "phone": "", "skill_tags": "hvac", "hourly_cost_cents": "8000"},
    )
    assert response.status_code == 302
    dana.refresh_from_db()
    assert dana.is_active is False  # checkbox absent means unchecked


def test_the_detail_splits_upcoming_from_past(browser, dana):
    from django.utils import timezone

    from records.services.appointments import create_appointment
    from records.services.customers import create_customer
    from records.services.jobs import create_job

    customer = create_customer({"name": "Bakery", "service_address": "18 Quay St"})
    job = create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})
    now = timezone.now().replace(microsecond=0)
    create_appointment(
        {
            "job_id": job.pk,
            "technician_id": dana.pk,
            "scheduled_start": (now - timezone.timedelta(days=7)).isoformat(),
            "scheduled_end": (now - timezone.timedelta(days=7, hours=-2)).isoformat(),
            "completion_notes": "Replaced igniter",
        }
    )
    create_appointment(
        {
            "job_id": job.pk,
            "technician_id": dana.pk,
            "scheduled_start": (now + timezone.timedelta(days=7)).isoformat(),
            "scheduled_end": (now + timezone.timedelta(days=7, hours=2)).isoformat(),
        }
    )
    body = browser.get(f"/technicians/{dana.pk}").content.decode()
    assert "Upcoming schedule" in body
    assert "Recent visits" in body
    assert "Replaced igniter" in body


def test_delete_is_admin_only(browser, admin_browser, dana):
    assert browser.post(f"/technicians/{dana.pk}/delete").status_code == 403
    assert admin_browser.post(f"/technicians/{dana.pk}/delete").status_code == 302
    assert Technician.objects.count() == 0
