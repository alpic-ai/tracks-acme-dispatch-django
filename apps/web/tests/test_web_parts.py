import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from records.models import Part, StockLevel
from records.services.inventory import adjust_stock, create_part

pytestmark = pytest.mark.django_db


@pytest.fixture
def browser(db):
    user = get_user_model().objects.create_user("casey@acme-dispatch.example", "Casey Brandt")
    client = Client()
    client.force_login(user)
    return client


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


def test_the_list_shows_prices_and_stock(browser, igniter):
    adjust_stock(igniter, 12)
    body = browser.get("/parts/").content.decode()
    assert "IGN-4420" in body
    assert "$8.50" in body
    assert "$12.99" in body
    assert "12" in body


def test_search_narrows_by_sku_or_name(browser, igniter):
    create_part(
        {"sku": "FLT-1601", "name": "Filter", "unit_cost_cents": 240, "unit_price_cents": 495}
    )
    body = browser.get("/parts/", {"q": "igniter"}).content.decode()
    assert "IGN-4420" in body
    assert "FLT-1601" not in body


def test_adding_a_part_creates_its_stock_row(browser):
    response = browser.post(
        "/parts/new",
        {
            "sku": "THR-8110",
            "name": "Programmable thermostat",
            "unit_cost_cents": "3900",
            "unit_price_cents": "5900",
        },
    )
    assert response.status_code == 302
    assert StockLevel.objects.get(part__sku="THR-8110").quantity_on_hand == 0


def test_the_margin_rule_surfaces_on_the_form(browser, igniter):
    response = browser.post(
        f"/parts/{igniter.pk}/edit",
        {
            "sku": "IGN-4420",
            "name": "Hot surface igniter",
            "unit_cost_cents": "850",
            "unit_price_cents": "800",
        },
    )
    assert response.status_code == 400
    assert b"unit price cannot be below unit cost" in response.content


def test_adjusting_stock_from_the_detail_page(browser, igniter):
    browser.post(f"/parts/{igniter.pk}/adjust", {"delta": "12"})
    assert StockLevel.objects.get(part=igniter).quantity_on_hand == 12
    response = browser.post(f"/parts/{igniter.pk}/adjust", {"delta": "-20"}, follow=True)
    assert "not enough stock on hand" in response.content.decode()
    assert StockLevel.objects.get(part=igniter).quantity_on_hand == 12


def test_a_junk_delta_is_reported_not_crashed(browser, igniter):
    response = browser.post(f"/parts/{igniter.pk}/adjust", {"delta": "many"}, follow=True)
    assert "delta must be an integer" in response.content.decode()


def test_delete_is_admin_only_and_guarded(browser, igniter):
    assert browser.post(f"/parts/{igniter.pk}/delete").status_code == 403
    admin = get_user_model().objects.create_user(
        "morgan@acme-dispatch.example", "Morgan Hale", role="admin"
    )
    admin_client = Client()
    admin_client.force_login(admin)
    assert admin_client.post(f"/parts/{igniter.pk}/delete").status_code == 302
    assert Part.objects.count() == 0
