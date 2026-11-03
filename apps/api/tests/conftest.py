import json

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from accounts.models import ApiToken
from acme_core import Role


class ApiClient:
    def __init__(self, plaintext=None):
        self._client = Client()
        self._auth = {"HTTP_AUTHORIZATION": f"Bearer {plaintext}"} if plaintext else {}

    def get(self, path, params=None):
        return self._client.get(path, params or {}, **self._auth)

    def post(self, path, payload=None, raw=None):
        data = raw if raw is not None else json.dumps(payload if payload is not None else {})
        return self._client.post(path, data, content_type="application/json", **self._auth)

    def patch(self, path, payload=None, raw=None):
        data = raw if raw is not None else json.dumps(payload if payload is not None else {})
        return self._client.patch(path, data, content_type="application/json", **self._auth)

    def delete(self, path):
        return self._client.delete(path, **self._auth)


@pytest.fixture
def make_client(db):
    def factory(user=None, *, token=None, name="tests"):
        if user is not None:
            _, token = ApiToken.objects.issue(user, name)
        return ApiClient(token)

    return factory


@pytest.fixture
def admin_user(db):
    return get_user_model().objects.create_user(
        "morgan@acme-dispatch.example", "Morgan Hale", role=Role.ADMIN
    )


@pytest.fixture
def dispatcher_user(db):
    return get_user_model().objects.create_user("casey@acme-dispatch.example", "Casey Brandt")


@pytest.fixture
def admin(admin_user, make_client):
    return make_client(admin_user)


@pytest.fixture
def api(dispatcher_user, make_client):
    return make_client(dispatcher_user)


@pytest.fixture
def anon(make_client):
    return make_client()
