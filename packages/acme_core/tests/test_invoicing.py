from datetime import UTC, datetime

import pytest

from acme_core import InvalidTransition, JobStatus, Priority, ValidationFailed
from acme_core.invoicing import check_invoiceable, draft_invoice
from acme_core.pricing import LaborItem, PartItem

VISIT = LaborItem(
    appointment_id=31,
    technician_name="Dana Reyes",
    hourly_cost_cents=8000,
    start=datetime(2025, 3, 12, 13, tzinfo=UTC),
    end=datetime(2025, 3, 12, 14, 30, tzinfo=UTC),
)
IGNITER = PartItem(
    job_part_id=18,
    sku="IGN-4420",
    name="Hot surface igniter",
    quantity=3,
    unit_price_cents=1299,
)


def draft(status: JobStatus, *, priority=Priority.NORMAL, already_invoiced=False):
    return draft_invoice(
        status=status,
        priority=priority,
        labor=[VISIT],
        parts=[IGNITER],
        already_invoiced=already_invoiced,
    )


def test_a_completed_job_prices():
    priced = draft(JobStatus.COMPLETED)
    assert priced.total_cents == 23097
    assert len(priced.line_items) == 2


def test_the_urgent_case_from_the_contract():
    priced = draft(JobStatus.COMPLETED, priority=Priority.URGENT)
    assert (priced.labor_cents, priced.parts_cents, priced.total_cents) == (19200, 3897, 25407)
    labor, part = priced.line_items
    assert labor.description == "Dana Reyes — 1.5h on 2025-03-12"
    assert part.description == "IGN-4420 — Hot surface igniter"


@pytest.mark.parametrize(
    "status",
    [
        JobStatus.REQUESTED,
        JobStatus.SCHEDULED,
        JobStatus.IN_PROGRESS,
        JobStatus.INVOICED,
        JobStatus.CANCELLED,
    ],
)
def test_only_a_completed_job_can_be_invoiced(status):
    with pytest.raises(InvalidTransition) as caught:
        draft(status)
    assert caught.value.message == "only a completed job can be invoiced"
    assert caught.value.code == "invalid_transition"


def test_a_second_invoice_is_refused_as_a_duplicate():
    with pytest.raises(ValidationFailed) as caught:
        draft(JobStatus.INVOICED, already_invoiced=True)
    assert caught.value.message == "job is already invoiced"
    assert caught.value.code == "validation_failed"


def test_the_duplicate_check_beats_the_status_check():
    # Both rules fire on an invoiced job; the caller needs the specific one.
    with pytest.raises(ValidationFailed):
        draft(JobStatus.COMPLETED, already_invoiced=True)


def test_the_eligibility_check_stands_alone():
    assert check_invoiceable(JobStatus.COMPLETED, already_invoiced=False) is None
