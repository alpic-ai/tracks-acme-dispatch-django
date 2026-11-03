import pytest

from records.models import Technician
from records.services.technicians import create_technician

pytestmark = pytest.mark.django_db


@pytest.fixture
def dana(db):
    return create_technician(
        {
            "name": "Dana Reyes",
            "phone": "555-0102",
            "skill_tags": ["hvac", "gas fitting"],
            "hourly_cost_cents": 8000,
        }
    )


@pytest.fixture
def lee(db):
    return create_technician(
        {"name": "Lee Fontaine", "skill_tags": ["plumbing"], "hourly_cost_cents": 7000}
    )


def test_the_payload_shape(api, dana):
    body = api.get(f"/api/v1/technicians/{dana.pk}").json()
    assert list(body) == [
        "id",
        "name",
        "phone",
        "skill_tags",
        "hourly_cost_cents",
        "is_active",
        "created_at",
        "updated_at",
    ]
    assert body["skill_tags"] == ["gas fitting", "hvac"]


def test_create_normalizes_tags_on_the_way_in(api):
    response = api.post(
        "/api/v1/technicians",
        {"name": "Priti Shah", "skill_tags": ["Electrical", "HVAC"], "hourly_cost_cents": 8500},
    )
    assert response.status_code == 201
    assert response.json()["skill_tags"] == ["electrical", "hvac"]


def test_a_bad_rate_reports_the_field(api):
    response = api.post("/api/v1/technicians", {"name": "Priti Shah", "hourly_cost_cents": -5})
    assert response.status_code == 400
    assert response.json()["error"]["fields"] == {
        "hourly_cost_cents": "hourly cost must be greater than zero"
    }


def test_is_active_filter(api, dana, lee):
    api.patch(f"/api/v1/technicians/{lee.pk}", {"is_active": False})
    active = api.get("/api/v1/technicians", {"is_active": "true"}).json()
    benched = api.get("/api/v1/technicians", {"is_active": "false"}).json()
    assert [item["id"] for item in active["items"]] == [dana.pk]
    assert [item["id"] for item in benched["items"]] == [lee.pk]


def test_a_non_boolean_is_active_filter_is_a_400(api):
    response = api.get("/api/v1/technicians", {"is_active": "1"})
    assert response.status_code == 400
    assert response.json()["error"]["message"] == "is_active must be true or false"


def test_skill_filter_matches_whole_tags_only(api, dana, lee):
    create_technician(
        {"name": "Aiko Tanaka", "skill_tags": ["hvac repair"], "hourly_cost_cents": 9000}
    )
    body = api.get("/api/v1/technicians", {"skill": "hvac"}).json()
    assert [item["name"] for item in body["items"]] == ["Dana Reyes"]


def test_skill_filter_folds_case_like_the_tags_do(api, dana):
    body = api.get("/api/v1/technicians", {"skill": "HVAC"}).json()
    assert body["total"] == 1


def test_patch_can_change_the_rate(api, dana):
    response = api.patch(f"/api/v1/technicians/{dana.pk}", {"hourly_cost_cents": 8200})
    assert response.status_code == 200
    assert response.json()["hourly_cost_cents"] == 8200


class TestDelete:
    def test_delete_is_admin_only(self, api, dana):
        response = api.delete(f"/api/v1/technicians/{dana.pk}")
        assert response.status_code == 403
        assert response.json()["error"] == {
            "code": "forbidden",
            "message": "admin access required",
        }
        assert Technician.objects.count() == 1

    def test_an_admin_may_delete(self, admin, dana):
        assert admin.delete(f"/api/v1/technicians/{dana.pk}").status_code == 204
        assert Technician.objects.count() == 0

    def test_a_technician_with_appointments_stays(self, admin, dana):
        from records.services.appointments import create_appointment
        from records.services.customers import create_customer
        from records.services.jobs import create_job

        customer = create_customer({"name": "Bakery", "service_address": "18 Quay St"})
        job = create_job({"customer_id": customer.pk, "title": "Furnace not igniting"})
        create_appointment(
            {
                "job_id": job.pk,
                "technician_id": dana.pk,
                "scheduled_start": "2025-03-12T13:00:00Z",
                "scheduled_end": "2025-03-12T14:30:00Z",
            }
        )
        response = admin.delete(f"/api/v1/technicians/{dana.pk}")
        assert response.status_code == 400
        assert (
            response.json()["error"]["message"]
            == "technician has appointments and cannot be deleted"
        )

    def test_the_role_check_runs_before_the_lookup(self, api):
        assert api.delete("/api/v1/technicians/999").status_code == 403
