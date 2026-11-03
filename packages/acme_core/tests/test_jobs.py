import itertools

import pytest

from acme_core import InvalidTransition, JobStatus, ValidationFailed
from acme_core.jobs import (
    allowed_transitions,
    can_transition,
    check_accepts_appointments,
    check_accepts_parts,
    check_transition,
    is_terminal,
)

LEGAL = {
    (JobStatus.REQUESTED, JobStatus.SCHEDULED),
    (JobStatus.REQUESTED, JobStatus.CANCELLED),
    (JobStatus.SCHEDULED, JobStatus.IN_PROGRESS),
    (JobStatus.SCHEDULED, JobStatus.CANCELLED),
    (JobStatus.IN_PROGRESS, JobStatus.COMPLETED),
    (JobStatus.IN_PROGRESS, JobStatus.CANCELLED),
    (JobStatus.COMPLETED, JobStatus.INVOICED),
}

INVOICING_HOP = (JobStatus.COMPLETED, JobStatus.INVOICED)

# Everything the transition entry point will actually perform.
TRANSITIONABLE = LEGAL - {INVOICING_HOP}

ALL_PAIRS = list(itertools.product(JobStatus, repeat=2))


@pytest.mark.parametrize(("current", "target"), ALL_PAIRS, ids=lambda s: s.value)
def test_every_pair_matches_the_contract(current, target):
    assert can_transition(current, target) is ((current, target) in LEGAL)


@pytest.mark.parametrize(("current", "target"), sorted(TRANSITIONABLE))
def test_legal_moves_are_accepted(current, target):
    assert check_transition(current, target, appointment_count=1) is None


@pytest.mark.parametrize(
    ("current", "target"),
    [pair for pair in ALL_PAIRS if pair not in TRANSITIONABLE],
    ids=lambda s: s.value,
)
def test_illegal_moves_are_rejected(current, target):
    with pytest.raises(InvalidTransition) as caught:
        check_transition(current, target, appointment_count=1)
    assert caught.value.message == f"cannot move a job from {current} to {target}"
    assert caught.value.code == "invalid_transition"


@pytest.mark.parametrize("current", list(JobStatus))
def test_invoiced_is_never_reachable_through_a_transition(current):
    with pytest.raises(InvalidTransition, match="cannot move a job from"):
        check_transition(current, JobStatus.INVOICED, appointment_count=1)


def test_the_machine_still_knows_about_the_invoicing_hop():
    assert can_transition(*INVOICING_HOP)


def test_scheduling_needs_an_appointment():
    with pytest.raises(ValidationFailed) as caught:
        check_transition(JobStatus.REQUESTED, JobStatus.SCHEDULED, appointment_count=0)
    assert caught.value.message == "a job needs an appointment before it can be scheduled"
    assert caught.value.code == "validation_failed"


@pytest.mark.parametrize("count", [1, 2, 9])
def test_scheduling_is_allowed_once_an_appointment_exists(count):
    assert (
        check_transition(JobStatus.REQUESTED, JobStatus.SCHEDULED, appointment_count=count)
        is None
    )


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (JobStatus.REQUESTED, JobStatus.CANCELLED),
        (JobStatus.SCHEDULED, JobStatus.IN_PROGRESS),
        (JobStatus.IN_PROGRESS, JobStatus.COMPLETED),
    ],
)
def test_other_moves_do_not_care_about_appointments(current, target):
    assert check_transition(current, target, appointment_count=0) is None


def test_an_illegal_move_to_scheduled_is_still_a_transition_error():
    with pytest.raises(InvalidTransition):
        check_transition(JobStatus.COMPLETED, JobStatus.SCHEDULED, appointment_count=0)


def test_a_job_cannot_stay_where_it_is():
    for status in JobStatus:
        assert not can_transition(status, status)


def test_terminal_statuses_have_no_way_out():
    assert allowed_transitions(JobStatus.INVOICED) == frozenset()
    assert allowed_transitions(JobStatus.CANCELLED) == frozenset()
    assert is_terminal(JobStatus.INVOICED)
    assert is_terminal(JobStatus.CANCELLED)


@pytest.mark.parametrize(
    "status",
    [
        JobStatus.REQUESTED,
        JobStatus.SCHEDULED,
        JobStatus.IN_PROGRESS,
        JobStatus.COMPLETED,
    ],
)
def test_open_statuses_are_not_terminal(status):
    assert not is_terminal(status)


@pytest.mark.parametrize(
    "status", [JobStatus.REQUESTED, JobStatus.SCHEDULED, JobStatus.IN_PROGRESS]
)
def test_open_jobs_accept_appointments(status):
    assert check_accepts_appointments(status) is None


@pytest.mark.parametrize(
    "status", [JobStatus.COMPLETED, JobStatus.INVOICED, JobStatus.CANCELLED]
)
def test_closed_jobs_refuse_appointments(status):
    with pytest.raises(ValidationFailed) as caught:
        check_accepts_appointments(status)
    assert caught.value.message == f"appointments cannot be added to a job that is {status}"


@pytest.mark.parametrize(
    "status",
    [
        JobStatus.REQUESTED,
        JobStatus.SCHEDULED,
        JobStatus.IN_PROGRESS,
        JobStatus.COMPLETED,
    ],
)
def test_parts_can_be_recorded_until_the_job_is_closed(status):
    assert check_accepts_parts(status) is None


@pytest.mark.parametrize("status", [JobStatus.INVOICED, JobStatus.CANCELLED])
def test_terminal_jobs_refuse_parts(status):
    with pytest.raises(ValidationFailed) as caught:
        check_accepts_parts(status)
    assert caught.value.message == f"parts cannot be added to a job that is {status}"


def test_cancellation_is_reachable_from_every_pre_completed_status():
    for status in (JobStatus.REQUESTED, JobStatus.SCHEDULED, JobStatus.IN_PROGRESS):
        assert JobStatus.CANCELLED in allowed_transitions(status)
    for status in (JobStatus.COMPLETED, JobStatus.INVOICED, JobStatus.CANCELLED):
        assert JobStatus.CANCELLED not in allowed_transitions(status)
