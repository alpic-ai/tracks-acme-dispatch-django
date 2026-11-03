import pytest

from records.models import Customer
from records.services.customers import create_customer
from records.services.jobs import create_job

pytestmark = pytest.mark.django_db


@pytest.fixture
def bakery(db):
    return create_customer(
        {
            "name": "Harbor Light Bakery",
            "contact_email": "orders@harborlight.example",
            "phone": "555-0138",
            "service_address": "18 Quay St",
            "notes": "Gate code 4415",
        }
    )


class TestList:
    def test_the_envelope_has_exactly_four_keys_in_order(self, api):
        body = api.get("/api/v1/customers").json()
        assert list(body) == ["items", "page", "per_page", "total"]
        assert body == {"items": [], "page": 1, "per_page": 20, "total": 0}

    def test_items_are_ordered_by_id(self, api, bakery):
        deli = create_customer({"name": "Quay Street Deli", "service_address": "2 Quay St"})
        body = api.get("/api/v1/customers").json()
        assert [item["id"] for item in body["items"]] == [bakery.pk, deli.pk]

    def test_pagination_slices_and_reports_the_real_total(self, api):
        for index in range(25):
            create_customer({"name": f"Customer {index:02d}", "service_address": "1 Main St"})
        body = api.get("/api/v1/customers", {"page": 2, "per_page": 10}).json()
        assert body["page"] == 2
        assert body["per_page"] == 10
        assert body["total"] == 25
        assert [item["name"] for item in body["items"]] == [
            f"Customer {index:02d}" for index in range(10, 20)
        ]

    def test_per_page_above_the_cap_is_clamped_not_an_error(self, api, bakery):
        body = api.get("/api/v1/customers", {"per_page": 500}).json()
        assert body["per_page"] == 100

    def test_the_cap_itself_passes_uncapped(self, api):
        for index in range(101):
            create_customer({"name": f"Customer {index:03d}", "service_address": "1 Main St"})
        body = api.get("/api/v1/customers", {"per_page": 100}).json()
        assert body["per_page"] == 100
        assert len(body["items"]) == 100
        assert body["total"] == 101

    @pytest.mark.parametrize(
        "params", [{"page": 0}, {"page": "x"}, {"per_page": -2}, {"per_page": "ten"}]
    )
    def test_non_positive_paging_is_a_400(self, api, params):
        response = api.get("/api/v1/customers", params)
        assert response.status_code == 400
        assert response.json()["error"] == {
            "code": "validation_failed",
            "message": "page and per_page must be positive integers",
        }

    def test_an_unknown_query_parameter_is_ignored(self, api, bakery):
        response = api.get("/api/v1/customers", {"sort": "name", "bogus": "1"})
        assert response.status_code == 200
        assert response.json()["total"] == 1

    def test_a_page_past_the_end_is_empty_with_the_real_total(self, api, bakery):
        body = api.get("/api/v1/customers", {"page": 9}).json()
        assert body["items"] == []
        assert body["total"] == 1

    def test_q_matches_name_or_address_case_insensitively(self, api, bakery):
        create_customer({"name": "Quay Street Deli", "service_address": "2 Quay St"})
        assert api.get("/api/v1/customers", {"q": "bakery"}).json()["total"] == 1
        assert api.get("/api/v1/customers", {"q": "QUAY"}).json()["total"] == 2
        assert api.get("/api/v1/customers", {"q": "nowhere"}).json()["total"] == 0


class TestCreate:
    def test_201_with_the_entity_and_snake_case_keys(self, api):
        response = api.post(
            "/api/v1/customers",
            {"name": "Quay Street Deli", "service_address": "2 Quay St"},
        )
        assert response.status_code == 201
        body = response.json()
        assert list(body) == [
            "id",
            "name",
            "contact_email",
            "phone",
            "service_address",
            "notes",
            "created_at",
            "updated_at",
        ]
        assert body["contact_email"] is None
        assert body["created_at"].endswith("Z")

    def test_validation_failures_carry_the_fields_map(self, api):
        response = api.post("/api/v1/customers", {"name": "", "service_address": "2 Quay St"})
        assert response.status_code == 400
        assert response.json()["error"] == {
            "code": "validation_failed",
            "message": "name must be between 1 and 160 characters",
            "fields": {"name": "name must be between 1 and 160 characters"},
        }

    def test_a_malformed_body_is_a_400(self, api):
        response = api.post("/api/v1/customers", raw="{not json")
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "invalid request body"

    def test_a_non_object_body_is_a_400(self, api):
        response = api.post("/api/v1/customers", raw="[1,2]")
        assert response.json()["error"]["message"] == "invalid request body"

    def test_the_wrong_content_type_is_a_400(self, api):
        response = api._client.post(
            "/api/v1/customers",
            "name=Deli&service_address=2+Quay+St",
            content_type="application/x-www-form-urlencoded",
            **api._auth,
        )
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "requests must be application/json"


class TestDetail:
    def test_get_returns_the_full_entity(self, api, bakery):
        body = api.get(f"/api/v1/customers/{bakery.pk}").json()
        assert body["name"] == "Harbor Light Bakery"
        assert body["notes"] == "Gate code 4415"

    def test_a_missing_id_is_a_404(self, api):
        response = api.get("/api/v1/customers/999")
        assert response.status_code == 404
        assert response.json()["error"] == {
            "code": "not_found",
            "message": "customer not found",
        }

    def test_patch_merges_and_nulls_clear(self, api, bakery):
        response = api.patch(
            f"/api/v1/customers/{bakery.pk}", {"phone": "555-0199", "notes": None}
        )
        assert response.status_code == 200
        body = response.json()
        assert body["phone"] == "555-0199"
        assert body["notes"] is None
        assert body["name"] == "Harbor Light Bakery"

    def test_delete_is_a_204_with_an_empty_body(self, api, bakery):
        response = api.delete(f"/api/v1/customers/{bakery.pk}")
        assert response.status_code == 204
        assert response.content == b""
        assert Customer.objects.count() == 0

    def test_a_customer_with_jobs_cannot_be_deleted(self, api, bakery):
        create_job({"customer_id": bakery.pk, "title": "Furnace not igniting"})
        response = api.delete(f"/api/v1/customers/{bakery.pk}")
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "customer has jobs and cannot be deleted"

    def test_put_is_not_part_of_the_surface(self, api, bakery):
        response = api._client.put(
            f"/api/v1/customers/{bakery.pk}", "{}", content_type="application/json", **api._auth
        )
        assert response.status_code == 404
