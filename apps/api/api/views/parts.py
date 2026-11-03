from django.db.models import Q
from django.http import HttpResponse

from api.errors import json_response
from api.pagination import paginate
from api.serializers import part_payload, stock_level_payload
from api.views.base import ApiView
from records.models import Part, StockLevel
from records.services.inventory import adjust_stock, create_part, delete_part, update_part


class PartList(ApiView):
    def get(self, request):
        rows = Part.objects.order_by("id")
        query = request.GET.get("q")
        if query:
            rows = rows.filter(Q(sku__icontains=query) | Q(name__icontains=query))
        return json_response(paginate(request, rows, part_payload))

    def post(self, request):
        part = create_part(self.body(request))
        return json_response(part_payload(part), status=201)


class PartDetail(ApiView):
    admin_methods = ("DELETE",)

    def get(self, request, pk):
        return json_response(part_payload(self.lookup(Part, pk, "part")))

    def patch(self, request, pk):
        part = self.lookup(Part, pk, "part")
        return json_response(part_payload(update_part(part, self.body(request))))

    def delete(self, request, pk):
        delete_part(self.lookup(Part, pk, "part"))
        return HttpResponse(status=204)


class StockLevelList(ApiView):
    def get(self, request):
        rows = StockLevel.objects.select_related("part").order_by("part_id")
        part_id = request.GET.get("part_id")
        if part_id is not None:
            rows = rows.filter(part_id=part_id) if part_id.isdigit() else rows.none()
        return json_response(paginate(request, rows, stock_level_payload))


class StockAdjust(ApiView):
    def post(self, request, part_id):
        part = self.lookup(Part, part_id, "part")
        stock = adjust_stock(part, self.body(request).get("delta"))
        return json_response(stock_level_payload(stock))
