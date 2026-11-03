from acme_core.errors import ValidationFailed


class FieldErrors:
    """Collects per-field failures so the caller hears about all of them at once.

    The raised error's message is the first failure in the order the fields were
    checked, which is the order the contract documents them.
    """

    def __init__(self) -> None:
        self._errors: dict[str, str] = {}

    def collect(self, field, check, /, *args, **kwargs):
        try:
            return check(*args, **kwargs)
        except ValidationFailed as exc:
            self._errors.setdefault(field, exc.message)
            return None

    def add(self, field: str, message: str) -> None:
        self._errors.setdefault(field, message)

    def check(self) -> None:
        if self._errors:
            first = next(iter(self._errors.values()))
            raise ValidationFailed(first, fields=self._errors)


def clean_text(
    value,
    *,
    label: str,
    max_length: int,
    min_length: int = 1,
    required: bool = True,
) -> str | None:
    if value is None and not required:
        return None
    if not isinstance(value, str):
        raise ValidationFailed(f"{label} must be a string")
    text = value.strip()
    if not required and not text:
        return None
    if not (min_length <= len(text) <= max_length):
        if required or min_length > 1:
            raise ValidationFailed(
                f"{label} must be between {min_length} and {max_length} characters"
            )
        raise ValidationFailed(f"{label} must be at most {max_length} characters")
    return text


def clean_email(value, *, label: str = "email", required: bool = True) -> str | None:
    text = clean_text(value, label=label, max_length=254, required=required)
    if text is None:
        return None
    if "@" not in text:
        raise ValidationFailed(f"{label} must contain @")
    return text


def clean_phone(value, *, required: bool = False) -> str | None:
    return clean_text(value, label="phone", min_length=7, max_length=32, required=required)


def clean_positive_int(value, *, label: str) -> int:
    # bool is an int subclass, and `true` is not a quantity of cents.
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationFailed(f"{label} must be an integer")
    if value < 1:
        raise ValidationFailed(f"{label} must be greater than zero")
    return value


def clean_bool(value, *, label: str) -> bool:
    if not isinstance(value, bool):
        raise ValidationFailed(f"{label} must be true or false")
    return value
