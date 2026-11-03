from acme_core.errors import ValidationFailed
from acme_core.technicians import clean_technician
from records.models import Technician
from records.services.shared import merged

FIELDS = ("name", "phone", "skill_tags", "hourly_cost_cents", "is_active")


def create_technician(payload):
    cleaned = clean_technician(
        name=payload.get("name"),
        phone=payload.get("phone"),
        skill_tags=payload.get("skill_tags", []),
        hourly_cost_cents=payload.get("hourly_cost_cents"),
        is_active=payload.get("is_active", True),
    )
    return Technician.objects.create(**cleaned)


def update_technician(technician, payload):
    cleaned = clean_technician(**merged(technician, payload, FIELDS))
    for field, value in cleaned.items():
        setattr(technician, field, value)
    technician.save()
    return technician


def delete_technician(technician):
    if technician.appointments.exists():
        raise ValidationFailed("technician has appointments and cannot be deleted")
    technician.delete()
