import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from records.models import JobPart, StockLevel
from records.services.customers import create_customer
from records.services.inventory import add_job_part, adjust_stock, create_part
from records.services.jobs import create_job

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


def test_recording_a_part_from_the_job_page(browser, job, igniter):
    response = browser.post(
        f"/jobs/{job.pk}/parts/add", {"part_id": igniter.pk, "quantity": "3"}
    )
    assert response.status_code == 302
    assert on_hand(igniter) == 7
    assert JobPart.objects.get().unit_price_cents == 1299


def test_running_dry_shows_the_stock_message(browser, job, igniter):
    response = browser.post(
        f"/jobs/{job.pk}/parts/add", {"part_id": igniter.pk, "quantity": "11"}, follow=True
    )
    assert "not enough stock on hand" in response.content.decode()
    assert on_hand(igniter) == 10


def test_returning_a_part_to_stock(browser, job, igniter):
    job_part = add_job_part(job, {"part_id": igniter.pk, "quantity": 3})
    response = browser.post(f"/job-parts/{job_part.pk}/remove")
    assert response.status_code == 302
    assert on_hand(igniter) == 10
    assert JobPart.objects.count() == 0


def test_the_form_hides_on_terminal_jobs(browser, job, igniter):
    from records.services.jobs import transition_job

    transition_job(job, "cancelled")
    body = browser.get(f"/jobs/{job.pk}").content.decode()
    assert "Record a part" not in body
