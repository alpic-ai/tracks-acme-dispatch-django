import pytest

from records.models import Part, StockLevel
from records.services.inventory import create_part

pytestmark = pytest.mark.django_db


@pytest.fixture
def igniter(db):
    return create_part(
        {
            "sku": "IGN-4420",
            "name": "Hot surface igniter",
            "unit_cost_cents": 850,
            "unit_price_cents": 1299,
        }
    )


class TestParts:
    def test_create_also_creates_the_stock_level(self, api):
        response = api.post(
            "/api/v1/parts",
            {
                "sku": "FLT-1601",
                "name": "Filter",
                "unit_cost_cents": 240,
                "unit_price_cents": 495,
            },
        )
        assert response.status_code == 201
        body = response.json()
        assert list(body) == [
            "id",
            "sku",
            "name",
            "unit_cost_cents",
            "unit_price_cents",
            "created_at",
            "updated_at",
        ]
        stock = StockLevel.objects.get(part_id=body["id"])
        assert stock.quantity_on_hand == 0

    def test_price_below_cost_is_refused_on_create_and_update(self, api, igniter):
        create = api.post(
            "/api/v1/parts",
            {"sku": "XX-1", "name": "X", "unit_cost_cents": 500, "unit_price_cents": 400},
        )
        assert create.status_code == 400
        assert create.json()["error"]["message"] == "unit price cannot be below unit cost"
        update = api.patch(f"/api/v1/parts/{igniter.pk}", {"unit_price_cents": 849})
        assert update.status_code == 400
        assert update.json()["error"]["message"] == "unit price cannot be below unit cost"

    def test_a_duplicate_sku_is_refused(self, api, igniter):
        response = api.post(
            "/api/v1/parts",
            {"sku": "IGN-4420", "name": "Copy", "unit_cost_cents": 1, "unit_price_cents": 1},
        )
        assert response.status_code == 400
        assert response.json()["error"]["fields"] == {"sku": "sku is already in use"}

    def test_q_searches_sku_and_name(self, api, igniter):
        create_part(
            {
                "sku": "FLT-1601",
                "name": "Filter",
                "unit_cost_cents": 240,
                "unit_price_cents": 495,
            }
        )
        assert api.get("/api/v1/parts", {"q": "ign"}).json()["total"] == 1
        assert api.get("/api/v1/parts", {"q": "filt"}).json()["total"] == 1

    def test_delete_is_admin_only(self, api, admin, igniter):
        assert api.delete(f"/api/v1/parts/{igniter.pk}").status_code == 403
        assert admin.delete(f"/api/v1/parts/{igniter.pk}").status_code == 204
        assert Part.objects.count() == 0


class TestStockLevels:
    def test_the_list_nests_the_part(self, api, igniter):
        body = api.get("/api/v1/stock-levels").json()
        assert body["total"] == 1
        item = body["items"][0]
        assert list(item) == [
            "id",
            "part_id",
            "quantity_on_hand",
            "part",
            "created_at",
            "updated_at",
        ]
        assert item["part"]["sku"] == "IGN-4420"
        assert item["quantity_on_hand"] == 0

    def test_the_part_id_filter(self, api, igniter):
        other = create_part(
            {
                "sku": "FLT-1601",
                "name": "Filter",
                "unit_cost_cents": 240,
                "unit_price_cents": 495,
            }
        )
        body = api.get("/api/v1/stock-levels", {"part_id": other.pk}).json()
        assert [item["part_id"] for item in body["items"]] == [other.pk]

    def test_adjust_returns_200_with_the_updated_level(self, api, igniter):
        response = api.post(f"/api/v1/stock-levels/{igniter.pk}/adjust", {"delta": 12})
        assert response.status_code == 200
        assert response.json()["quantity_on_hand"] == 12

    def test_a_draining_adjustment_is_a_409_and_writes_nothing(self, api, igniter):
        api.post(f"/api/v1/stock-levels/{igniter.pk}/adjust", {"delta": 3})
        response = api.post(f"/api/v1/stock-levels/{igniter.pk}/adjust", {"delta": -4})
        assert response.status_code == 409
        assert response.json()["error"] == {
            "code": "insufficient_stock",
            "message": "not enough stock on hand",
        }
        assert StockLevel.objects.get(part=igniter).quantity_on_hand == 3

    def test_a_zero_delta_is_a_400(self, api, igniter):
        response = api.post(f"/api/v1/stock-levels/{igniter.pk}/adjust", {"delta": 0})
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "delta must not be zero"

    def test_adjusting_an_unknown_part_is_a_404(self, api):
        response = api.post("/api/v1/stock-levels/999/adjust", {"delta": 1})
        assert response.status_code == 404
        assert response.json()["error"]["message"] == "part not found"
