import pytest
from django.contrib.auth import get_user_model

from acme_core import Role

pytestmark = pytest.mark.django_db

User = get_user_model()


def test_create_user_folds_the_address_and_hashes_the_password():
    user = User.objects.create_user("Ops@Example.COM", "Rosa Diaz", password="clipboard-mint")
    assert user.email == "ops@example.com"
    assert user.password != "clipboard-mint"
    assert user.check_password("clipboard-mint")


def test_a_new_user_is_an_active_dispatcher():
    user = User.objects.create_user("d@example.com", "Dee")
    assert user.role == Role.DISPATCHER
    assert user.is_active is True
    assert user.is_admin is False


def test_without_a_password_the_account_cannot_log_in():
    user = User.objects.create_user("d@example.com", "Dee")
    assert not user.has_usable_password()


def test_role_is_the_only_admin_switch():
    user = User.objects.create_user("a@example.com", "Ada", role=Role.ADMIN)
    assert user.is_admin is True
