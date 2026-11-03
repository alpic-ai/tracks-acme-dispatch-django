import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from acme_core import Role

pytestmark = pytest.mark.django_db

User = get_user_model()


@pytest.fixture
def admin(db):
    return User.objects.create_user(
        "morgan@acme-dispatch.example", "Morgan Hale", role=Role.ADMIN
    )


@pytest.fixture
def browser(admin):
    client = Client()
    client.force_login(admin)
    return client


def test_dispatchers_never_see_the_user_screens(db):
    casey = User.objects.create_user("casey@acme-dispatch.example", "Casey Brandt")
    client = Client()
    client.force_login(casey)
    assert client.get("/users/").status_code == 403
    assert client.get("/users/new").status_code == 403


def test_creating_an_account_with_a_password(browser):
    response = browser.post(
        "/users/new",
        {
            "email": "Noor@Example.COM",
            "name": "Noor Haddad",
            "role": "dispatcher",
            "password": "quayside-9pin",
        },
    )
    assert response.status_code == 302
    noor = User.objects.get(email="noor@example.com")
    assert noor.check_password("quayside-9pin")


def test_a_short_password_is_rejected_by_the_validators(browser):
    response = browser.post(
        "/users/new",
        {
            "email": "noor@example.com",
            "name": "Noor Haddad",
            "role": "dispatcher",
            "password": "short",
        },
    )
    assert response.status_code == 400
    assert User.objects.filter(email="noor@example.com").exists() is False


def test_without_a_password_the_account_waits(browser):
    browser.post(
        "/users/new",
        {
            "email": "noor@example.com",
            "name": "Noor Haddad",
            "role": "dispatcher",
            "password": "",
        },
    )
    noor = User.objects.get(email="noor@example.com")
    assert not noor.has_usable_password()


def test_a_duplicate_email_surfaces(browser, admin):
    response = browser.post(
        "/users/new",
        {
            "email": "MORGAN@acme-dispatch.example",
            "name": "Copycat",
            "role": "dispatcher",
            "password": "",
        },
    )
    assert response.status_code == 400
    assert b"email is already in use" in response.content


def test_the_edit_form_hides_the_self_switches(browser, admin):
    body = browser.get(f"/users/{admin.pk}/edit").content.decode()
    assert "another admin has to change your role" in body
    assert 'name="is_active"' not in body


def test_editing_yourself_cannot_deactivate_you(browser, admin):
    response = browser.post(
        f"/users/{admin.pk}/edit",
        {"email": admin.email, "name": "Morgan Hale", "password": ""},
    )
    assert response.status_code == 302
    admin.refresh_from_db()
    assert admin.is_active is True
    assert admin.role == Role.ADMIN


def test_demoting_the_other_admin_when_covered(browser, admin):
    second = User.objects.create_user(
        "second@acme-dispatch.example", "Second Admin", role=Role.ADMIN
    )
    response = browser.post(
        f"/users/{second.pk}/edit",
        {
            "email": second.email,
            "name": second.name,
            "role": "dispatcher",
            "is_active": "on",
            "password": "",
        },
    )
    assert response.status_code == 302
    second.refresh_from_db()
    assert second.role == Role.DISPATCHER


def test_the_web_ui_refuses_self_deletion_outright(browser, admin):
    # Unlike the API, the web UI never allows deleting your own account, even
    # when another admin exists to cover the seat.
    User.objects.create_user("second@acme-dispatch.example", "Second Admin", role=Role.ADMIN)
    response = browser.post(f"/users/{admin.pk}/delete", follow=True)
    assert "you cannot delete your own account here" in response.content.decode()
    assert User.objects.filter(pk=admin.pk).exists()


def test_removing_a_dispatcher_works(browser, admin):
    casey = User.objects.create_user("casey@acme-dispatch.example", "Casey Brandt")
    response = browser.post(f"/users/{casey.pk}/delete")
    assert response.status_code == 302
    assert User.objects.filter(pk=casey.pk).exists() is False
