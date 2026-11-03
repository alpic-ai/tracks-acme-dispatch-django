from django.http import HttpResponse

from api.errors import json_response
from api.pagination import paginate
from api.serializers import appointment_payload
from api.views.base import ApiView
from records.models import Appointment
from records.services.appointments import (
    create_appointment,
    delete_appointment,
    parse_timestamp,
    update_appointment,
)


def _filtered(request):
    rows = Appointment.objects.order_by("scheduled_start", "id")
    job_id = request.GET.get("job_id")
    if job_id is not None:
        rows = rows.filter(job_id=job_id) if job_id.isdigit() else rows.none()
    technician_id = request.GET.get("technician_id")
    if technician_id is not None:
        rows = (
            rows.filter(technician_id=technician_id) if technician_id.isdigit() else rows.none()
        )
    # Both bounds inclusive, per the contract: from <= scheduled_start <= to.
    start = request.GET.get("from")
    if start is not None:
        rows = rows.filter(scheduled_start__gte=parse_timestamp(start, label="from"))
    end = request.GET.get("to")
    if end is not None:
        rows = rows.filter(scheduled_start__lte=parse_timestamp(end, label="to"))
    return rows


class AppointmentList(ApiView):
    def get(self, request):
        return json_response(paginate(request, _filtered(request), appointment_payload))

    def post(self, request):
        appointment = create_appointment(self.body(request))
        return json_response(appointment_payload(appointment), status=201)


class AppointmentDetail(ApiView):
    def get(self, request, pk):
        return json_response(appointment_payload(self.lookup(Appointment, pk, "appointment")))

    def patch(self, request, pk):
        appointment = self.lookup(Appointment, pk, "appointment")
        return json_response(
            appointment_payload(update_appointment(appointment, self.body(request)))
        )

    def delete(self, request, pk):
        delete_appointment(self.lookup(Appointment, pk, "appointment"))
        return HttpResponse(status=204)
