from django.db import transaction

from acme_core import JobStatus, LaborItem, PartItem, Priority, draft_invoice
from acme_core.pricing import line_item_payload
from records.models import InvoiceRecord, Job


def invoice_job(job):
    with transaction.atomic():
        job = Job.objects.select_for_update().get(pk=job.pk)
        labor = [
            LaborItem(
                appointment_id=appointment.pk,
                technician_name=appointment.technician.name,
                hourly_cost_cents=appointment.technician.hourly_cost_cents,
                start=appointment.scheduled_start,
                end=appointment.scheduled_end,
            )
            for appointment in job.appointments.select_related("technician")
        ]
        parts = [
            PartItem(
                job_part_id=job_part.pk,
                sku=job_part.part.sku,
                name=job_part.part.name,
                quantity=job_part.quantity,
                unit_price_cents=job_part.unit_price_cents,
            )
            for job_part in job.job_parts.select_related("part")
        ]
        priced = draft_invoice(
            status=JobStatus(job.status),
            priority=Priority(job.priority),
            labor=labor,
            parts=parts,
            already_invoiced=InvoiceRecord.objects.filter(job=job).exists(),
        )
        record = InvoiceRecord.objects.create(
            job=job,
            labor_cents=priced.labor_cents,
            parts_cents=priced.parts_cents,
            total_cents=priced.total_cents,
            line_items=[line_item_payload(line) for line in priced.line_items],
        )
        job.status = JobStatus.INVOICED
        job.save()
    return record
