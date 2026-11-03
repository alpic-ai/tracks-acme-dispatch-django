from collections.abc import Mapping
from typing import ClassVar


class DomainError(Exception):
    """A rule the caller broke. `code` is the value the API puts on the wire."""

    code: ClassVar[str] = "validation_failed"

    def __init__(self, message: str, *, fields: Mapping[str, str] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.fields: dict[str, str] = dict(fields or {})


class ValidationFailed(DomainError):
    code = "validation_failed"


class NotFound(DomainError):
    code = "not_found"


class InvalidTransition(DomainError):
    code = "invalid_transition"


class ScheduleConflict(DomainError):
    code = "schedule_conflict"


class InsufficientStock(DomainError):
    code = "insufficient_stock"
