import pytest

from acme_core import Role, ValidationFailed
from acme_core.users import (
    check_admin_remains,
    check_deactivation,
    check_role_change,
    clean_role,
    clean_user,
)


class TestCleanUser:
    def test_the_address_is_folded_to_lower_case(self):
        cleaned = clean_user(email="Ops@Example.COM", name="Rosa Diaz")
        assert cleaned["email"] == "ops@example.com"

    def test_defaults(self):
        cleaned = clean_user(email="ops@example.com", name="Rosa Diaz")
        assert cleaned["role"] is Role.DISPATCHER
        assert cleaned["is_active"] is True

    def test_an_admin_can_be_described_explicitly(self):
        cleaned = clean_user(
            email="lead@example.com", name="Sam Okoye", role="admin", is_active=False
        )
        assert cleaned["role"] is Role.ADMIN
        assert cleaned["is_active"] is False

    @pytest.mark.parametrize(
        ("field", "value", "message"),
        [
            ("email", "nobody", "email must contain @"),
            ("email", None, "email must be a string"),
            ("name", "", "name must be between 1 and 120 characters"),
            ("role", "supervisor", "unknown role"),
            ("is_active", "no", "is active must be true or false"),
        ],
    )
    def test_each_field_rule(self, field, value, message):
        data = {"email": "ops@example.com", "name": "Rosa Diaz"}
        data[field] = value
        with pytest.raises(ValidationFailed) as caught:
            clean_user(**data)
        assert caught.value.fields == {field: message}


def test_clean_role_accepts_the_enum_or_its_value():
    assert clean_role("dispatcher") is Role.DISPATCHER
    assert clean_role(Role.ADMIN) is Role.ADMIN
    with pytest.raises(ValidationFailed, match="unknown role"):
        clean_role("owner")


def test_nobody_changes_their_own_role():
    with pytest.raises(ValidationFailed) as caught:
        check_role_change(own_account=True)
    assert caught.value.message == "you cannot change your own role"
    check_role_change(own_account=False)


def test_nobody_deactivates_their_own_account():
    with pytest.raises(ValidationFailed) as caught:
        check_deactivation(own_account=True)
    assert caught.value.message == "you cannot deactivate yourself"
    check_deactivation(own_account=False)


def test_the_last_active_admin_stays():
    with pytest.raises(ValidationFailed) as caught:
        check_admin_remains(last_active_admin=True)
    assert caught.value.message == "cannot remove the last active admin"
    check_admin_remains(last_active_admin=False)
