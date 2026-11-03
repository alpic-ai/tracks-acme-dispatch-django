import json

from django.db.models import TextField
from django.db.models.functions import Cast
from django.http import HttpResponse

from api.errors import json_response
from api.pagination import paginate
from api.serializers import technician_payload
from api.views.base import ApiView, boolean_param
from records.models import Technician
from records.services.technicians import (
    create_technician,
    delete_technician,
    update_technician,
)


def _filtered(request):
    rows = Technician.objects.order_by("id")
    is_active = boolean_param(request, "is_active")
    if is_active is not None:
        rows = rows.filter(is_active=is_active)
    skill = request.GET.get("skill")
    if skill:
        # Tags are stored lower-case, so the query folds to match. SQLite has no
        # JSON containment lookup; matching the serialized token ("hvac", quotes
        # included) is an exact tag match against the stored array.
        token = json.dumps(skill.strip().lower())
        rows = rows.annotate(tags_text=Cast("skill_tags", TextField())).filter(
            tags_text__contains=token
        )
    return rows


class TechnicianList(ApiView):
    def get(self, request):
        return json_response(paginate(request, _filtered(request), technician_payload))

    def post(self, request):
        technician = create_technician(self.body(request))
        return json_response(technician_payload(technician), status=201)


class TechnicianDetail(ApiView):
    admin_methods = ("DELETE",)

    def get(self, request, pk):
        return json_response(technician_payload(self.lookup(Technician, pk, "technician")))

    def patch(self, request, pk):
        technician = self.lookup(Technician, pk, "technician")
        return json_response(
            technician_payload(update_technician(technician, self.body(request)))
        )

    def delete(self, request, pk):
        delete_technician(self.lookup(Technician, pk, "technician"))
        return HttpResponse(status=204)
