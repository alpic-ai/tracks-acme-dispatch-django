from django.db import transaction

from acme_core import JobStatus, ValidationFailed
from acme_core.jobs import check_accepts_parts
from acme_core.parts import clean_part
from acme_core.stock import adjust, consume, release
from records.models import JobPart, Part, StockAdjustment, StockLevel
from records.services.shared import merged, resolve

FIELDS = ("sku", "name", "unit_cost_cents", "unit_price_cents")


def _check_sku_free(sku, *, existing=None):
    taken = Part.objects.filter(sku=sku).exclude(pk=existing.pk if existing else None)
    if taken.exists():
        raise ValidationFailed("sku is already in use", fields={"sku": "sku is already in use"})


def create_part(payload):
    cleaned = clean_part(**{field: payload.get(field) for field in FIELDS})
    _check_sku_free(cleaned["sku"])
    with transaction.atomic():
        part = Part.objects.create(**cleaned)
        # Every part tracks stock from day one, starting empty.
        StockLevel.objects.create(part=part)
    return part


def update_part(part, payload):
    cleaned = clean_part(**merged(part, payload, FIELDS))
    _check_sku_free(cleaned["sku"], existing=part)
    for field, value in cleaned.items():
        setattr(part, field, value)
    part.save()
    return part


def delete_part(part):
    if part.job_parts.exists():
        raise ValidationFailed("part has been used on jobs and cannot be deleted")
    part.delete()


def adjust_stock(part, delta, note="manual adjustment"):
    if isinstance(delta, bool) or not isinstance(delta, int):
        raise ValidationFailed("delta must be an integer")
    with transaction.atomic():
        stock = StockLevel.objects.select_for_update().get(part=part)
        stock.quantity_on_hand = adjust(stock.quantity_on_hand, delta)
        stock.save()
        StockAdjustment.objects.create(
            stock_level=stock, delta=delta, quantity_after=stock.quantity_on_hand, note=note
        )
    return stock


def add_job_part(job, payload):
    check_accepts_parts(JobStatus(job.status))
    part = resolve(Part, payload.get("part_id"), "part")
    quantity = payload.get("quantity")
    if isinstance(quantity, bool) or not isinstance(quantity, int):
        raise ValidationFailed("quantity must be an integer")
    with transaction.atomic():
        stock = StockLevel.objects.select_for_update().get(part=part)
        stock.quantity_on_hand = consume(stock.quantity_on_hand, quantity)
        stock.save()
        StockAdjustment.objects.create(
            stock_level=stock,
            delta=-quantity,
            quantity_after=stock.quantity_on_hand,
            note=f"used on job #{job.pk}",
        )
        return JobPart.objects.create(
            job=job, part=part, quantity=quantity, unit_price_cents=part.unit_price_cents
        )


def remove_job_part(job_part):
    if job_part.job.status == JobStatus.INVOICED:
        raise ValidationFailed("an invoiced job cannot be changed")
    with transaction.atomic():
        stock = StockLevel.objects.select_for_update().get(part_id=job_part.part_id)
        stock.quantity_on_hand = release(stock.quantity_on_hand, job_part.quantity)
        stock.save()
        StockAdjustment.objects.create(
            stock_level=stock,
            delta=job_part.quantity,
            quantity_after=stock.quantity_on_hand,
            note=f"returned from job #{job_part.job_id}",
        )
        job_part.delete()
