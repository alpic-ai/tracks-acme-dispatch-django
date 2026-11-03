import pytest

from acme_core import JobStatus, ScheduleConflict, ValidationFailed
from records.models import Appointment, Job
from records.services.appointments import (
    create_appointment,
    delete_appointment,
    parse_timestamp,
    update_appointment,
)
from records.services.customers import create_customer
from records.services.jobs import create_job, transition_job
from records.services.technicians import create_technician

pytestmark = pytest.mark.django_db


@pytest.fixture
def job():
    customer = create_customer({"name": "Harbor Light Bakery", "service_address": "18 Quay St"})
    return create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})


@pytest.fixture
def technician():
    return create_technician({"name": "Dana Reyes", "hourly_cost_cents": 8000})


def book(job, technician, start="2025-03-12T13:00:00Z", end="2025-03-12T14:30:00Z", **extra):
    payload = {
        "job_id": job.pk,
        "technician_id": technician.pk,
        "scheduled_start": start,
        "scheduled_end": end,
    }
    payload.update(extra)
    return create_appointment(payload)


class TestCreate:
    def test_a_clean_booking_lands(self, job, technician):
        appointment = book(job, technician)
        assert appointment.scheduled_start.isoformat() == "2025-03-12T13:00:00+00:00"
        assert appointment.completion_notes is None

    def test_offsets_are_normalized_to_utc(self, job, technician):
        appointment = book(job, technician, start="2025-03-12T08:00:00-05:00")
        assert appointment.scheduled_start.isoformat() == "2025-03-12T13:00:00+00:00"

    @pytest.mark.parametrize("value", ["yesterday", "2025-03-12T13:00:00", None, 5])
    def test_timestamps_must_be_iso_and_zoned(self, job, technician, value):
        with pytest.raises(ValidationFailed) as caught:
            book(job, technician, start=value)
        assert caught.value.message == "scheduled_start must be an ISO-8601 UTC timestamp"

    def test_the_window_must_run_forward(self, job, technician):
        with pytest.raises(ValidationFailed, match="appointment must end after it starts"):
            book(job, technician, start="2025-03-12T14:00:00Z", end="2025-03-12T14:00:00Z")

    def test_a_double_booking_is_a_conflict(self, job, technician):
        book(job, technician)
        with pytest.raises(ScheduleConflict) as caught:
            book(job, technician, start="2025-03-12T14:00:00Z", end="2025-03-12T15:00:00Z")
        assert caught.value.message == "technician is already booked for that time"

    def test_touching_slots_are_not_a_conflict(self, job, technician):
        book(job, technician)
        second = book(job, technician, start="2025-03-12T14:30:00Z", end="2025-03-12T15:30:00Z")
        assert Appointment.objects.count() == 2
        del second

    def test_another_technician_is_free_to_take_the_slot(self, job, technician):
        book(job, technician)
        other = create_technician({"name": "Lee Fontaine", "hourly_cost_cents": 7000})
        book(job, other)
        assert Appointment.objects.count() == 2

    def test_an_inactive_technician_takes_no_new_work(self, job, technician):
        technician.is_active = False
        technician.save()
        with pytest.raises(ValidationFailed, match="technician is not active"):
            book(job, technician)

    def test_a_cancelled_job_takes_no_appointments(self, job, technician):
        transition_job(job, "cancelled")
        with pytest.raises(ValidationFailed) as caught:
            book(job, technician)
        assert caught.value.message == "appointments cannot be added to a job that is cancelled"

    def test_the_job_must_exist(self, technician):
        with pytest.raises(ValidationFailed, match="job_id must exist"):
            create_appointment(
                {
                    "job_id": 999,
                    "technician_id": technician.pk,
                    "scheduled_start": "2025-03-12T13:00:00Z",
                    "scheduled_end": "2025-03-12T14:00:00Z",
                }
            )


class TestUpdate:
    def test_a_reschedule_does_not_conflict_with_itself(self, job, technician):
        appointment = book(job, technician)
        update_appointment(appointment, {"scheduled_start": "2025-03-12T13:30:00Z"})
        appointment.refresh_from_db()
        assert appointment.scheduled_start.isoformat() == "2025-03-12T13:30:00+00:00"

    def test_a_reschedule_still_conflicts_with_siblings(self, job, technician):
        book(job, technician)
        later = book(job, technician, start="2025-03-12T15:00:00Z", end="2025-03-12T16:00:00Z")
        with pytest.raises(ScheduleConflict):
            update_appointment(later, {"scheduled_start": "2025-03-12T14:00:00Z"})

    def test_notes_can_be_added_after_the_job_closes(self, job, technician):
        appointment = book(job, technician)
        transition_job(job, "scheduled")
        transition_job(job, "in_progress")
        transition_job(job, "completed")
        update_appointment(appointment, {"completion_notes": "Replaced igniter"})
        appointment.refresh_from_db()
        assert appointment.completion_notes == "Replaced igniter"

    def test_moving_to_a_closed_job_is_refused(self, job, technician):
        appointment = book(job, technician)
        customer = job.customer
        cancelled = create_job({"customer_id": customer.pk, "title": "Old request"})
        transition_job(cancelled, "cancelled")
        with pytest.raises(ValidationFailed, match="cancelled"):
            update_appointment(appointment, {"job_id": cancelled.pk})

    def test_handing_the_slot_to_a_busy_technician_is_a_conflict(self, job, technician):
        appointment = book(job, technician)
        other = create_technician({"name": "Lee Fontaine", "hourly_cost_cents": 7000})
        book(job, other)
        with pytest.raises(ScheduleConflict):
            update_appointment(appointment, {"technician_id": other.pk})


class TestTransitions:
    def test_scheduling_requires_an_appointment(self, job):
        with pytest.raises(ValidationFailed) as caught:
            transition_job(job, "scheduled")
        assert caught.value.message == "a job needs an appointment before it can be scheduled"

    def test_the_happy_path_reaches_completed(self, job, technician):
        book(job, technician)
        for target in ("scheduled", "in_progress", "completed"):
            transition_job(job, target)
        job.refresh_from_db()
        assert job.status == JobStatus.COMPLETED

    def test_unknown_status_values_are_refused_up_front(self, job):
        with pytest.raises(ValidationFailed, match="unknown status"):
            transition_job(job, "done")

    def test_invoiced_is_not_reachable_from_here(self, job, technician):
        book(job, technician)
        for target in ("scheduled", "in_progress", "completed"):
            transition_job(job, target)
        with pytest.raises(Exception, match="cannot move a job from completed to invoiced"):
            transition_job(job, "invoiced")


def test_delete_frees_the_slot(job, technician):
    appointment = book(job, technician)
    delete_appointment(appointment)
    assert Appointment.objects.count() == 0
    book(job, technician)


def test_parse_timestamp_accepts_datetimes_from_forms():
    from datetime import UTC, datetime

    moment = parse_timestamp(datetime(2025, 3, 12, 13, 0, tzinfo=UTC), label="scheduled_start")
    assert moment.isoformat() == "2025-03-12T13:00:00+00:00"


def test_deleting_a_job_takes_its_appointments_along(job, technician):
    from records.services.jobs import delete_job

    book(job, technician)
    delete_job(job)
    assert Appointment.objects.count() == 0
    assert Job.objects.count() == 0
