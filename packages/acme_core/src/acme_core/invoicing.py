from collections.abc import Iterable

from acme_core.enums import JobStatus, Priority
from acme_core.errors import InvalidTransition, ValidationFailed
from acme_core.pricing import LaborItem, PartItem, PricedInvoice, price_invoice


def check_invoiceable(status: JobStatus, *, already_invoiced: bool) -> None:
    # A job that already has a record breaks both rules at once. The duplicate
    # wins, so the caller hears about the record instead of about the status.
    if already_invoiced:
        raise ValidationFailed("job is already invoiced")
    if status is not JobStatus.COMPLETED:
        raise InvalidTransition("only a completed job can be invoiced")


def draft_invoice(
    *,
    status: JobStatus,
    priority: Priority,
    labor: Iterable[LaborItem],
    parts: Iterable[PartItem],
    already_invoiced: bool,
) -> PricedInvoice:
    """Price a completed job. The caller persists the result and moves the job
    to `invoiced` in the same transaction."""
    check_invoiceable(status, already_invoiced=already_invoiced)
    return price_invoice(priority=priority, labor=labor, parts=parts)
