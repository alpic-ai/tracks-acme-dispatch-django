import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from acme_core import Role

pytestmark = pytest.mark.django_db


@pytest.fixture
def casey(db):
    return get_user_model().objects.create_user(
        "casey@acme-dispatch.example", "Casey Brandt", password="dispatch-dev"
    )


def test_the_dashboard_requires_a_session(client):
    response = client.get("/")
    assert response.status_code == 302
    assert response.url.startswith("/accounts/login/")


def test_login_with_email_and_password(client, casey):
    response = client.post(
        "/accounts/login/",
        {"login": "casey@acme-dispatch.example", "password": "dispatch-dev"},
    )
    assert response.status_code == 302
    assert response.url == "/"
    assert client.get("/").status_code == 200


def test_the_login_form_folds_the_email_case(client, casey):
    response = client.post(
        "/accounts/login/",
        {"login": "CASEY@acme-dispatch.example", "password": "dispatch-dev"},
    )
    assert response.status_code == 302


def test_a_wrong_password_stays_on_the_form(client, casey):
    response = client.post(
        "/accounts/login/",
        {"login": "casey@acme-dispatch.example", "password": "wrong"},
    )
    assert response.status_code == 200
    assert b"Sign in" in response.content


def test_an_inactive_user_cannot_log_in(client, casey):
    get_user_model().objects.filter(pk=casey.pk).update(is_active=False)
    response = client.post(
        "/accounts/login/",
        {"login": "casey@acme-dispatch.example", "password": "dispatch-dev"},
    )
    assert response.status_code == 302
    assert response.url == "/accounts/inactive/"
    # ...and no session was established
    assert client.get("/").status_code == 302
    assert client.get("/").url.startswith("/accounts/login/")


def test_signup_is_closed(client):
    assert b"invite-only" in client.get("/accounts/signup/").content


def test_logout_ends_the_session(client, casey):
    client.post(
        "/accounts/login/",
        {"login": "casey@acme-dispatch.example", "password": "dispatch-dev"},
    )
    response = client.post("/accounts/logout/")
    assert response.status_code == 302
    assert client.get("/").status_code == 302


def test_the_dashboard_board_counts_by_status(casey):
    from records.services.customers import create_customer
    from records.services.jobs import create_job

    customer = create_customer({"name": "Bakery", "service_address": "18 Quay St"})
    create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})
    client = Client()
    client.force_login(casey)
    body = client.get("/").content.decode()
    assert "Job board" in body
    assert "requested" in body


def test_the_empty_state_reads_like_a_hint(casey):
    client = Client()
    client.force_login(casey)
    assert b"No jobs yet" in client.get("/").content


class TestTokenScreen:
    @pytest.fixture
    def admin_client(self, db):
        admin = get_user_model().objects.create_user(
            "morgan@acme-dispatch.example", "Morgan Hale", role=Role.ADMIN
        )
        client = Client()
        client.force_login(admin)
        return client

    def test_dispatchers_are_kept_out(self, casey):
        client = Client()
        client.force_login(casey)
        assert client.get("/tokens/").status_code == 403

    def test_the_plaintext_shows_exactly_once(self, admin_client, casey):
        response = admin_client.post("/tokens/issue", {"user": casey.pk, "name": "reporting"})
        assert response.status_code == 302
        first = admin_client.get("/tokens/").content.decode()
        assert "shown only this once" in first

        from accounts.models import ApiToken

        token = ApiToken.objects.get(name="reporting")
        plaintext = first.split("<code>")[1].split("</code>")[0]
        assert ApiToken.digest(plaintext) == token.token_hash

        second = admin_client.get("/tokens/").content.decode()
        assert "shown only this once" not in second
        assert plaintext not in second

    def test_a_blank_name_is_rejected(self, admin_client, casey):
        response = admin_client.post("/tokens/issue", {"user": casey.pk, "name": "  "})
        assert response.status_code == 400
        assert b"name must be between 1 and 80 characters" in response.content

    def test_revoking_kills_the_token(self, admin_client, casey):
        from accounts.models import ApiToken

        token, _ = ApiToken.objects.issue(casey, "old integration")
        response = admin_client.post(f"/tokens/{token.pk}/delete")
        assert response.status_code == 302
        assert ApiToken.objects.count() == 0
