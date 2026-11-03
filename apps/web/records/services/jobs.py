from django.db import transaction

from acme_core import JobStatus, ValidationFailed
from acme_core.jobs import check_transition, clean_job_fields, parse_status
from acme_core.stock import release
from records.models import Customer, Job, StockAdjustment, StockLevel
from records.services.shared import merged, resolve

FIELDS = ("title", "description", "priority")


def create_job(payload):
    customer = resolve(Customer, payload.get("customer_id"), "customer")
    cleaned = clean_job_fields(
        title=payload.get("title"),
        description=payload.get("description"),
        priority=payload.get("priority", "normal"),
    )
    # status in the body is ignored: every job starts at requested.
    return Job.objects.create(customer=customer, **cleaned)


def update_job(job, payload):
    cleaned = clean_job_fields(**merged(job, payload, FIELDS))
    if "customer_id" in payload:
        job.customer = resolve(Customer, payload["customer_id"], "customer")
    for field, value in cleaned.items():
        setattr(job, field, value)
    job.save()
    return job


def delete_job(job):
    if job.status == JobStatus.INVOICED:
        raise ValidationFailed("an invoiced job cannot be deleted")
    with transaction.atomic():
        # A deleted job's parts go back on the shelf before the rows cascade away.
        for job_part in job.job_parts.all():
            stock = StockLevel.objects.select_for_update().get(part_id=job_part.part_id)
            stock.quantity_on_hand = release(stock.quantity_on_hand, job_part.quantity)
            stock.save()
            StockAdjustment.objects.create(
                stock_level=stock,
                delta=job_part.quantity,
                quantity_after=stock.quantity_on_hand,
                note=f"job #{job.pk} deleted",
            )
        job.delete()


def transition_job(job, value):
    target = parse_status(value)
    check_transition(JobStatus(job.status), target, appointment_count=job.appointments.count())
    job.status = target
    job.save()
    return job
