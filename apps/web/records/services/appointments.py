from datetime import UTC, datetime

from acme_core import Booking, JobStatus, ValidationFailed
from acme_core.jobs import check_accepts_appointments
from acme_core.scheduling import check_availability, clean_completion_notes
from acme_core.technicians import check_assignable
from records.models import Appointment, Job, Technician
from records.services.shared import resolve


def parse_timestamp(value, *, label):
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, str):
        try:
            moment = datetime.fromisoformat(value)
        except ValueError:
            moment = None
    else:
        moment = None
    if moment is None or moment.utcoffset() is None:
        raise ValidationFailed(f"{label} must be an ISO-8601 UTC timestamp")
    return moment.astimezone(UTC)


def _check_slot(technician, start, end, *, appointment_id=None):
    candidate = Booking(technician_id=technician.pk, start=start, end=end, id=appointment_id)
    # The whole calendar for one technician is small; handing it to the core
    # keeps the half-open overlap rule in exactly one place.
    booked = [
        Booking(
            technician_id=technician.pk,
            start=row.scheduled_start,
            end=row.scheduled_end,
            id=row.pk,
        )
        for row in technician.appointments.all()
    ]
    check_availability(candidate, booked)


def create_appointment(payload):
    job = resolve(Job, payload.get("job_id"), "job")
    check_accepts_appointments(JobStatus(job.status))
    technician = resolve(Technician, payload.get("technician_id"), "technician")
    check_assignable(technician.is_active)
    start = parse_timestamp(payload.get("scheduled_start"), label="scheduled_start")
    end = parse_timestamp(payload.get("scheduled_end"), label="scheduled_end")
    notes = clean_completion_notes(payload.get("completion_notes"))
    _check_slot(technician, start, end)
    return Appointment.objects.create(
        job=job,
        technician=technician,
        scheduled_start=start,
        scheduled_end=end,
        completion_notes=notes,
    )


def update_appointment(appointment, payload):
    if "job_id" in payload and payload["job_id"] != appointment.job_id:
        job = resolve(Job, payload["job_id"], "job")
        check_accepts_appointments(JobStatus(job.status))
        appointment.job = job
    if "technician_id" in payload and payload["technician_id"] != appointment.technician_id:
        technician = resolve(Technician, payload["technician_id"], "technician")
        check_assignable(technician.is_active)
        appointment.technician = technician
    if "scheduled_start" in payload:
        appointment.scheduled_start = parse_timestamp(
            payload["scheduled_start"], label="scheduled_start"
        )
    if "scheduled_end" in payload:
        appointment.scheduled_end = parse_timestamp(
            payload["scheduled_end"], label="scheduled_end"
        )
    if "completion_notes" in payload:
        appointment.completion_notes = clean_completion_notes(payload["completion_notes"])
    _check_slot(
        appointment.technician,
        appointment.scheduled_start,
        appointment.scheduled_end,
        appointment_id=appointment.pk,
    )
    appointment.save()
    return appointment


def delete_appointment(appointment):
    appointment.delete()
