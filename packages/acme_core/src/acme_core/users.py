from acme_core.enums import Role
from acme_core.errors import ValidationFailed
from acme_core.validation import FieldErrors, clean_bool, clean_email, clean_text


def clean_role(value) -> Role:
    try:
        return Role(value)
    except ValueError:
        raise ValidationFailed("unknown role") from None


def clean_user(*, email, name, role=Role.DISPATCHER, is_active=True) -> dict:
    errors = FieldErrors()
    address = errors.collect("email", clean_email, email)
    cleaned = {
        # Uniqueness is case-insensitive, so the address is stored folded.
        "email": address.lower() if address is not None else None,
        "name": errors.collect("name", clean_text, name, label="name", max_length=120),
        "role": errors.collect("role", clean_role, role),
        "is_active": errors.collect("is_active", clean_bool, is_active, label="is active"),
    }
    errors.check()
    return cleaned


def check_role_change(*, own_account: bool) -> None:
    if own_account:
        raise ValidationFailed("you cannot change your own role")


def check_deactivation(*, own_account: bool) -> None:
    if own_account:
        raise ValidationFailed("you cannot deactivate yourself")


def check_admin_remains(*, last_active_admin: bool) -> None:
    """Guards delete, deactivation, and demotion alike: each is a removal."""
    if last_active_admin:
        raise ValidationFailed("cannot remove the last active admin")
