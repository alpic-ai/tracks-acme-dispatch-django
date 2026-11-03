from acme_core.errors import ValidationFailed
from acme_core.validation import (
    FieldErrors,
    clean_bool,
    clean_phone,
    clean_positive_int,
    clean_text,
)


def clean_skill_tags(value) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(tag, str) for tag in value):
        raise ValidationFailed("skill tags must be an array of strings")
    tags = set()
    for raw in value:
        tag = raw.strip().lower()
        if not 1 <= len(tag) <= 40:
            raise ValidationFailed("each skill tag must be between 1 and 40 characters")
        tags.add(tag)
    return sorted(tags)


def clean_technician(
    *, name, skill_tags, hourly_cost_cents, phone=None, is_active=True
) -> dict:
    errors = FieldErrors()
    cleaned = {
        "name": errors.collect("name", clean_text, name, label="name", max_length=120),
        "phone": errors.collect("phone", clean_phone, phone),
        "skill_tags": errors.collect("skill_tags", clean_skill_tags, skill_tags),
        "hourly_cost_cents": errors.collect(
            "hourly_cost_cents", clean_positive_int, hourly_cost_cents, label="hourly cost"
        ),
        "is_active": errors.collect("is_active", clean_bool, is_active, label="is active"),
    }
    errors.check()
    return cleaned


def check_assignable(is_active: bool) -> None:
    if not is_active:
        raise ValidationFailed("technician is not active")
