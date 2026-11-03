from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

from acme_core import Role, ValidationFailed
from acme_core.users import (
    check_admin_remains,
    check_deactivation,
    check_role_change,
    clean_user,
)
from records.services.shared import merged

FIELDS = ("email", "name", "role", "is_active")


def _clean_password(payload, user=None):
    """`password` is accepted but optional; an explicit `null` on PATCH is
    ignored rather than treated as a clear — password is not a nullable field."""
    if "password" not in payload or payload["password"] is None:
        return None
    password = payload["password"]
    try:
        validate_password(password, user)
    except DjangoValidationError as exc:
        message = exc.messages[0]
        raise ValidationFailed(message, fields={"password": message}) from None
    return password


def _users():
    return get_user_model().objects


def _check_email_free(email, existing=None):
    taken = _users().filter(email=email)
    if existing is not None:
        taken = taken.exclude(pk=existing.pk)
    if taken.exists():
        raise ValidationFailed(
            "email is already in use", fields={"email": "email is already in use"}
        )


def _last_active_admin(user):
    """Would removing this user leave the admin seat empty?"""
    if user.role != Role.ADMIN or not user.is_active:
        return False
    others = _users().filter(role=Role.ADMIN, is_active=True).exclude(pk=user.pk)
    return not others.exists()


def create_user(payload):
    cleaned = clean_user(
        email=payload.get("email"),
        name=payload.get("name"),
        role=payload.get("role", "dispatcher"),
        is_active=payload.get("is_active", True),
    )
    _check_email_free(cleaned["email"])
    password = _clean_password(payload)
    # Without a password the account cannot log in until someone sets one.
    return _users().create_user(password=password, **cleaned)


def update_user(actor, target, payload):
    cleaned = clean_user(**merged(target, payload, FIELDS))
    if cleaned["role"] != target.role:
        check_role_change(own_account=actor.pk == target.pk)
        if target.role == Role.ADMIN:
            check_admin_remains(last_active_admin=_last_active_admin(target))
    if not cleaned["is_active"] and target.is_active:
        check_deactivation(own_account=actor.pk == target.pk)
        check_admin_remains(last_active_admin=_last_active_admin(target))
    _check_email_free(cleaned["email"], existing=target)
    password = _clean_password(payload, target)
    for field, value in cleaned.items():
        setattr(target, field, value)
    if password:
        target.set_password(password)
    target.save()
    return target


def delete_user(actor, target):
    check_admin_remains(last_active_admin=_last_active_admin(target))
    target.delete()
