import pytest

from records.models import Job
from records.services.appointments import create_appointment
from records.services.customers import create_customer
from records.services.jobs import create_job, transition_job
from records.services.technicians import create_technician

pytestmark = pytest.mark.django_db


@pytest.fixture
def bakery(db):
    return create_customer({"name": "Harbor Light Bakery", "service_address": "18 Quay St"})


@pytest.fixture
def job(bakery):
    return create_job(
        {
            "customer_id": bakery.pk,
            "title": "Furnace not igniting",
            "description": "Pilot light out, customer reports clicking",
            "priority": "urgent",
        }
    )


def book(job, start="2025-03-12T13:00:00Z", end="2025-03-12T14:30:00Z"):
    technician = create_technician({"name": "Dana Reyes", "hourly_cost_cents": 8000})
    return create_appointment(
        {
            "job_id": job.pk,
            "technician_id": technician.pk,
            "scheduled_start": start,
            "scheduled_end": end,
        }
    )


class TestList:
    def test_the_list_shape_is_flat(self, api, job):
        item = api.get("/api/v1/jobs").json()["items"][0]
        assert list(item) == [
            "id",
            "customer_id",
            "title",
            "description",
            "priority",
            "status",
            "created_at",
            "updated_at",
        ]

    def test_status_accepts_a_comma_separated_list(self, api, bakery, job):
        other = create_job({"customer_id": bakery.pk, "title": "Second"})
        book(other)
        transition_job(other, "scheduled")
        both = api.get("/api/v1/jobs", {"status": "requested,scheduled"}).json()
        one = api.get("/api/v1/jobs", {"status": "scheduled"}).json()
        assert both["total"] == 2
        assert one["total"] == 1

    def test_priority_and_customer_filters(self, api, bakery, job):
        deli = create_customer({"name": "Deli", "service_address": "2 Quay St"})
        create_job({"customer_id": deli.pk, "title": "Case running warm"})
        assert api.get("/api/v1/jobs", {"priority": "urgent"}).json()["total"] == 1
        assert api.get("/api/v1/jobs", {"customer_id": deli.pk}).json()["total"] == 1

    def test_q_matches_the_title(self, api, job):
        assert api.get("/api/v1/jobs", {"q": "furnace"}).json()["total"] == 1
        assert api.get("/api/v1/jobs", {"q": "boiler"}).json()["total"] == 0

    def test_an_unknown_status_filter_value_is_a_400(self, api):
        response = api.get("/api/v1/jobs", {"status": "done"})
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "unknown status"

    def test_one_bad_token_in_a_status_list_fails_the_whole_filter(self, api):
        response = api.get("/api/v1/jobs", {"status": "requested,done"})
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "unknown status"

    def test_an_unknown_priority_filter_value_is_a_400(self, api):
        response = api.get("/api/v1/jobs", {"priority": "asap"})
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "unknown priority"


class TestCreateAndDetail:
    def test_create_ignores_status_and_starts_requested(self, api, bakery):
        response = api.post(
            "/api/v1/jobs",
            {"customer_id": bakery.pk, "title": "New request", "status": "completed"},
        )
        assert response.status_code == 201
        body = response.json()
        assert body["status"] == "requested"
        assert body["appointments"] == []
        assert body["job_parts"] == []
        assert body["invoice_record_id"] is None

    def test_a_missing_customer_is_a_400_not_a_404(self, api):
        response = api.post("/api/v1/jobs", {"customer_id": 999, "title": "New request"})
        assert response.status_code == 400
        assert response.json()["error"]["fields"] == {"customer_id": "must exist"}
        assert response.json()["error"]["message"] == "customer_id must exist"

    def test_the_detail_nests_appointments_in_schedule_order(self, api, job):
        appointment = book(job)
        body = api.get(f"/api/v1/jobs/{job.pk}").json()
        assert [a["id"] for a in body["appointments"]] == [appointment.pk]
        assert body["appointments"][0]["scheduled_start"] == "2025-03-12T13:00:00Z"
        keys = list(body)
        assert (
            keys.index("appointments")
            < keys.index("job_parts")
            < keys.index("invoice_record_id")
        )

    def test_patch_ignores_status(self, api, job):
        response = api.patch(
            f"/api/v1/jobs/{job.pk}", {"status": "cancelled", "priority": "low"}
        )
        assert response.status_code == 200
        assert response.json()["status"] == "requested"
        assert response.json()["priority"] == "low"


class TestTransition:
    def test_the_happy_path(self, api, job):
        book(job)
        for target in ("scheduled", "in_progress", "completed"):
            response = api.post(f"/api/v1/jobs/{job.pk}/transition", {"status": target})
            assert response.status_code == 200
            assert response.json()["status"] == target

    def test_an_unknown_status_is_a_400(self, api, job):
        response = api.post(f"/api/v1/jobs/{job.pk}/transition", {"status": "done"})
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "unknown status"

    def test_a_legal_enum_value_that_is_not_a_legal_move_is_a_409(self, api, job):
        response = api.post(f"/api/v1/jobs/{job.pk}/transition", {"status": "completed"})
        assert response.status_code == 409
        assert response.json()["error"] == {
            "code": "invalid_transition",
            "message": "cannot move a job from requested to completed",
        }

    def test_scheduling_without_an_appointment_is_a_400(self, api, job):
        response = api.post(f"/api/v1/jobs/{job.pk}/transition", {"status": "scheduled"})
        assert response.status_code == 400
        assert (
            response.json()["error"]["message"]
            == "a job needs an appointment before it can be scheduled"
        )

    def test_invoiced_is_never_reachable_through_transition(self, api, job):
        book(job)
        for target in ("scheduled", "in_progress", "completed"):
            api.post(f"/api/v1/jobs/{job.pk}/transition", {"status": target})
        response = api.post(f"/api/v1/jobs/{job.pk}/transition", {"status": "invoiced"})
        assert response.status_code == 409


class TestDelete:
    def test_a_plain_job_deletes(self, api, job):
        assert api.delete(f"/api/v1/jobs/{job.pk}").status_code == 204
        assert Job.objects.count() == 0

    def test_an_invoiced_job_is_protected(self, api, job):
        from records.services.invoicing import invoice_job

        book(job)
        for target in ("scheduled", "in_progress", "completed"):
            transition_job(job, target)
        invoice_job(job)
        response = api.delete(f"/api/v1/jobs/{job.pk}")
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "an invoiced job cannot be deleted"
