import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from records.models import Customer
from records.services.customers import create_customer

pytestmark = pytest.mark.django_db


@pytest.fixture
def browser(db):
    user = get_user_model().objects.create_user("casey@acme-dispatch.example", "Casey Brandt")
    client = Client()
    client.force_login(user)
    return client


@pytest.fixture
def bakery(db):
    return create_customer(
        {"name": "Harbor Light Bakery", "service_address": "18 Quay St", "phone": "555-0138"}
    )


def test_the_list_shows_customers_and_search_narrows_it(browser, bakery):
    create_customer({"name": "Quay Street Deli", "service_address": "2 Quay St"})
    body = browser.get("/customers/").content.decode()
    assert "Harbor Light Bakery" in body
    assert "Quay Street Deli" in body
    narrowed = browser.get("/customers/", {"q": "bakery"}).content.decode()
    assert "Harbor Light Bakery" in narrowed
    assert "Quay Street Deli" not in narrowed


def test_the_empty_state(browser):
    assert b"No customers yet" in browser.get("/customers/").content


def test_the_no_match_state(browser, bakery):
    assert "Nothing matches" in browser.get("/customers/", {"q": "zzz"}).content.decode()


def test_create_via_the_form(browser):
    response = browser.post(
        "/customers/new",
        {
            "name": "Quay Street Deli",
            "service_address": "2 Quay St",
            "contact_email": "",
            "phone": "",
            "notes": "",
        },
    )
    assert response.status_code == 302
    customer = Customer.objects.get()
    assert customer.name == "Quay Street Deli"
    assert customer.contact_email is None


def test_a_bad_form_re_renders_with_the_field_error(browser):
    response = browser.post(
        "/customers/new",
        {
            "name": "",
            "service_address": "2 Quay St",
            "contact_email": "nope",
            "phone": "",
            "notes": "",
        },
    )
    assert response.status_code == 400
    body = response.content.decode()
    assert "name must be between 1 and 160 characters" in body
    assert "contact email must contain @" in body
    # what was typed stays in the form
    assert 'value="2 Quay St"' in body
    assert Customer.objects.count() == 0


def test_edit_pre_fills_and_saves(browser, bakery):
    body = browser.get(f"/customers/{bakery.pk}/edit").content.decode()
    assert 'value="Harbor Light Bakery"' in body
    response = browser.post(
        f"/customers/{bakery.pk}/edit",
        {
            "name": "Harbor Light Bakery",
            "service_address": "20 Quay St",
            "contact_email": "",
            "phone": "555-0138",
            "notes": "",
        },
    )
    assert response.status_code == 302
    bakery.refresh_from_db()
    assert bakery.service_address == "20 Quay St"


def test_delete_only_offered_without_jobs_and_guarded_anyway(browser, bakery):
    from records.services.jobs import create_job

    create_job({"customer_id": bakery.pk, "title": "Furnace not igniting"})
    detail = browser.get(f"/customers/{bakery.pk}").content.decode()
    assert "Delete customer" not in detail
    response = browser.post(f"/customers/{bakery.pk}/delete", follow=True)
    assert "customer has jobs and cannot be deleted" in response.content.decode()
    assert Customer.objects.count() == 1


def test_delete_works_for_a_customer_without_jobs(browser, bakery):
    response = browser.post(f"/customers/{bakery.pk}/delete")
    assert response.status_code == 302
    assert Customer.objects.count() == 0


def test_everything_requires_a_session(bakery):
    anonymous = Client()
    for path in ("/customers/", f"/customers/{bakery.pk}", "/customers/new"):
        assert anonymous.get(path).status_code == 302
