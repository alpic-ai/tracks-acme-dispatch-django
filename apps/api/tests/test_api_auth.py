import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from accounts.models import ApiToken
from acme_core import Role

pytestmark = pytest.mark.django_db


def test_no_token_is_401(anon):
    response = anon.get("/api/v1/customers")
    assert response.status_code == 401
    assert response.json() == {
        "error": {"code": "unauthorized", "message": "invalid or missing token"}
    }


@pytest.mark.parametrize(
    "header",
    ["Bearer", "Bearer ", "Token abc123", "abc123", "bearer abc123"],
)
def test_a_malformed_header_is_401(db, header):
    response = Client().get("/api/v1/customers", HTTP_AUTHORIZATION=header)
    assert response.status_code == 401


def test_an_unknown_token_is_401(make_client):
    response = make_client(token="not-a-real-token").get("/api/v1/customers")
    assert response.status_code == 401


def test_a_token_for_an_inactive_user_is_401(dispatcher_user, make_client):
    client = make_client(dispatcher_user)
    get_user_model().objects.filter(pk=dispatcher_user.pk).update(is_active=False)
    assert client.get("/api/v1/customers").status_code == 401


def test_a_valid_token_gets_through(api):
    assert api.get("/api/v1/customers").status_code == 200


def test_use_stamps_last_used_at(dispatcher_user, make_client):
    client = make_client(dispatcher_user, name="stamped")
    token = ApiToken.objects.get(name="stamped")
    assert token.last_used_at is None
    client.get("/api/v1/customers")
    token.refresh_from_db()
    assert token.last_used_at is not None


def test_both_roles_may_read(admin, api):
    for client in (admin, api):
        assert client.get("/api/v1/customers").status_code == 200


def test_unknown_paths_are_a_json_404(api):
    response = api.get("/api/v1/reports")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "not found"}}


def test_unknown_paths_still_require_a_token(anon):
    assert anon.get("/api/v1/reports").status_code == 401


def test_admin_role_lives_on_the_user_not_the_token(admin_user, make_client):
    admin_client = make_client(admin_user)
    get_user_model().objects.filter(pk=admin_user.pk).update(role=Role.DISPATCHER)
    # Still authenticated; role checks are covered per-route elsewhere.
    assert admin_client.get("/api/v1/customers").status_code == 200
