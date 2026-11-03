import pytest

from records.models import Appointment
from records.services.appointments import create_appointment
from records.services.customers import create_customer
from records.services.jobs import create_job, transition_job
from records.services.technicians import create_technician

pytestmark = pytest.mark.django_db


@pytest.fixture
def job(db):
    customer = create_customer({"name": "Harbor Light Bakery", "service_address": "18 Quay St"})
    return create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})


@pytest.fixture
def dana(db):
    return create_technician({"name": "Dana Reyes", "hourly_cost_cents": 8000})


@pytest.fixture
def lee(db):
    return create_technician({"name": "Lee Fontaine", "hourly_cost_cents": 7000})


def payload(job, technician, start, end):
    return {
        "job_id": job.pk,
        "technician_id": technician.pk,
        "scheduled_start": start,
        "scheduled_end": end,
    }


class TestCreate:
    def test_201_matches_the_contract_example_shape(self, api, job, dana):
        response = api.post(
            "/api/v1/appointments",
            payload(job, dana, "2025-03-12T13:00:00Z", "2025-03-12T14:30:00Z"),
        )
        assert response.status_code == 201
        body = response.json()
        assert list(body) == [
            "id",
            "job_id",
            "technician_id",
            "scheduled_start",
            "scheduled_end",
            "completion_notes",
            "created_at",
            "updated_at",
        ]
        assert body["scheduled_start"] == "2025-03-12T13:00:00Z"
        assert body["completion_notes"] is None

    def test_an_overlap_is_a_409(self, api, job, dana):
        api.post(
            "/api/v1/appointments",
            payload(job, dana, "2025-03-12T13:00:00Z", "2025-03-12T14:30:00Z"),
        )
        response = api.post(
            "/api/v1/appointments",
            payload(job, dana, "2025-03-12T14:00:00Z", "2025-03-12T15:00:00Z"),
        )
        assert response.status_code == 409
        assert response.json()["error"] == {
            "code": "schedule_conflict",
            "message": "technician is already booked for that time",
        }
        assert Appointment.objects.count() == 1

    def test_touching_slots_are_fine(self, api, job, dana):
        api.post(
            "/api/v1/appointments",
            payload(job, dana, "2025-03-12T13:00:00Z", "2025-03-12T14:00:00Z"),
        )
        response = api.post(
            "/api/v1/appointments",
            payload(job, dana, "2025-03-12T14:00:00Z", "2025-03-12T15:00:00Z"),
        )
        assert response.status_code == 201

    def test_a_backwards_window_is_a_400(self, api, job, dana):
        response = api.post(
            "/api/v1/appointments",
            payload(job, dana, "2025-03-12T14:00:00Z", "2025-03-12T13:00:00Z"),
        )
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "appointment must end after it starts"

    def test_a_closed_job_is_a_400(self, api, job, dana):
        transition_job(job, "cancelled")
        response = api.post(
            "/api/v1/appointments",
            payload(job, dana, "2025-03-12T13:00:00Z", "2025-03-12T14:00:00Z"),
        )
        assert response.status_code == 400
        assert (
            response.json()["error"]["message"]
            == "appointments cannot be added to a job that is cancelled"
        )


class TestListFilters:
    @pytest.fixture
    def three(self, job, dana, lee):
        first = create_appointment(
            payload(job, dana, "2025-03-12T13:00:00Z", "2025-03-12T14:00:00Z")
        )
        second = create_appointment(
            payload(job, lee, "2025-03-12T09:00:00Z", "2025-03-12T10:00:00Z")
        )
        third = create_appointment(
            payload(job, dana, "2025-03-14T09:00:00Z", "2025-03-14T10:00:00Z")
        )
        return first, second, third

    def test_ordering_is_by_start_then_id(self, api, three):
        first, second, third = three
        body = api.get("/api/v1/appointments").json()
        assert [item["id"] for item in body["items"]] == [second.pk, first.pk, third.pk]

    def test_technician_filter(self, api, three, dana):
        body = api.get("/api/v1/appointments", {"technician_id": dana.pk}).json()
        assert body["total"] == 2

    def test_job_filter(self, api, three, job):
        assert api.get("/api/v1/appointments", {"job_id": job.pk}).json()["total"] == 3
        assert api.get("/api/v1/appointments", {"job_id": 999}).json()["total"] == 0

    def test_both_window_bounds_are_inclusive(self, api, three):
        body = api.get(
            "/api/v1/appointments",
            {"from": "2025-03-12T13:00:00Z", "to": "2025-03-14T09:00:00Z"},
        ).json()
        # 13:00 on the 12th and 09:00 on the 14th both sit exactly on a bound.
        assert body["total"] == 2

    def test_a_bad_window_value_is_a_400(self, api, three):
        response = api.get("/api/v1/appointments", {"from": "yesterday"})
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "from must be an ISO-8601 UTC timestamp"


def test_sub_second_input_is_kept_but_the_wire_shows_whole_seconds(api, job, dana):
    response = api.post(
        "/api/v1/appointments",
        payload(job, dana, "2025-03-12T13:00:00.250000Z", "2025-03-12T14:00:00.750000Z"),
    )
    assert response.status_code == 201
    body = response.json()
    # Stored precisely (the duration still prices exactly); rendered to the second.
    assert body["scheduled_start"] == "2025-03-12T13:00:00Z"
    assert body["scheduled_end"] == "2025-03-12T14:00:00Z"


class TestUpdateAndDelete:
    def test_a_reschedule_does_not_trip_over_itself(self, api, job, dana):
        appointment = create_appointment(
            payload(job, dana, "2025-03-12T13:00:00Z", "2025-03-12T14:00:00Z")
        )
        response = api.patch(
            f"/api/v1/appointments/{appointment.pk}",
            {
                "scheduled_start": "2025-03-12T13:30:00Z",
                "scheduled_end": "2025-03-12T14:30:00Z",
            },
        )
        assert response.status_code == 200
        assert response.json()["scheduled_start"] == "2025-03-12T13:30:00Z"

    def test_a_reschedule_into_a_busy_slot_is_a_409(self, api, job, dana):
        create_appointment(payload(job, dana, "2025-03-12T09:00:00Z", "2025-03-12T10:00:00Z"))
        appointment = create_appointment(
            payload(job, dana, "2025-03-12T13:00:00Z", "2025-03-12T14:00:00Z")
        )
        response = api.patch(
            f"/api/v1/appointments/{appointment.pk}",
            {
                "scheduled_start": "2025-03-12T09:30:00Z",
                "scheduled_end": "2025-03-12T10:30:00Z",
            },
        )
        assert response.status_code == 409

    def test_reassigning_to_an_inactive_technician_is_a_400(self, api, job, dana, lee):
        appointment = create_appointment(
            payload(job, dana, "2025-03-12T13:00:00Z", "2025-03-12T14:00:00Z")
        )
        lee.is_active = False
        lee.save()
        response = api.patch(
            f"/api/v1/appointments/{appointment.pk}", {"technician_id": lee.pk}
        )
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "technician is not active"

    def test_delete_is_a_204(self, api, job, dana):
        appointment = create_appointment(
            payload(job, dana, "2025-03-12T13:00:00Z", "2025-03-12T14:00:00Z")
        )
        assert api.delete(f"/api/v1/appointments/{appointment.pk}").status_code == 204
        assert Appointment.objects.count() == 0
