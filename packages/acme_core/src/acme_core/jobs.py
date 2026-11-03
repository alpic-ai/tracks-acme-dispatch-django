from acme_core.enums import JobStatus, Priority
from acme_core.errors import InvalidTransition, ValidationFailed
from acme_core.validation import FieldErrors, clean_text

_NEXT: dict[JobStatus, frozenset[JobStatus]] = {
    JobStatus.REQUESTED: frozenset({JobStatus.SCHEDULED, JobStatus.CANCELLED}),
    JobStatus.SCHEDULED: frozenset({JobStatus.IN_PROGRESS, JobStatus.CANCELLED}),
    JobStatus.IN_PROGRESS: frozenset({JobStatus.COMPLETED, JobStatus.CANCELLED}),
    JobStatus.COMPLETED: frozenset({JobStatus.INVOICED}),
    JobStatus.INVOICED: frozenset(),
    JobStatus.CANCELLED: frozenset(),
}

TERMINAL_STATUSES = frozenset({JobStatus.INVOICED, JobStatus.CANCELLED})

SCHEDULABLE_STATUSES = frozenset(
    {JobStatus.REQUESTED, JobStatus.SCHEDULED, JobStatus.IN_PROGRESS}
)


def allowed_transitions(current: JobStatus) -> frozenset[JobStatus]:
    return _NEXT[current]


def can_transition(current: JobStatus, target: JobStatus) -> bool:
    return target in _NEXT[current]


def is_terminal(status: JobStatus) -> bool:
    return status in TERMINAL_STATUSES


def check_transition(current: JobStatus, target: JobStatus, *, appointment_count: int) -> None:
    """Guard the generic transition path.

    `invoiced` is part of the machine but is not offered here: creating the
    invoice record is what moves a completed job, so asking for it directly is
    always refused.
    """
    if target is JobStatus.INVOICED or not can_transition(current, target):
        raise InvalidTransition(f"cannot move a job from {current} to {target}")
    if target is JobStatus.SCHEDULED and appointment_count < 1:
        raise ValidationFailed("a job needs an appointment before it can be scheduled")


def parse_status(value) -> JobStatus:
    try:
        return JobStatus(value)
    except ValueError:
        raise ValidationFailed("unknown status") from None


def clean_priority(value) -> Priority:
    try:
        return Priority(value)
    except ValueError:
        raise ValidationFailed("unknown priority") from None


def clean_job_fields(*, title, description=None, priority=Priority.NORMAL) -> dict:
    errors = FieldErrors()
    cleaned = {
        "title": errors.collect("title", clean_text, title, label="title", max_length=160),
        "description": errors.collect(
            "description",
            clean_text,
            description,
            label="description",
            max_length=4000,
            required=False,
        ),
        "priority": errors.collect("priority", clean_priority, priority),
    }
    errors.check()
    return cleaned


def check_accepts_appointments(status: JobStatus) -> None:
    if status not in SCHEDULABLE_STATUSES:
        raise ValidationFailed(f"appointments cannot be added to a job that is {status}")


def check_accepts_parts(status: JobStatus) -> None:
    if is_terminal(status):
        raise ValidationFailed(f"parts cannot be added to a job that is {status}")
