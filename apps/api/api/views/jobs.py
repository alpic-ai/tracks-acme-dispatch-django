from django.http import HttpResponse

from acme_core.jobs import clean_priority, parse_status
from api.errors import json_response
from api.pagination import paginate
from api.serializers import job_detail_payload, job_payload
from api.views.base import ApiView
from records.models import Job
from records.services.jobs import create_job, delete_job, transition_job, update_job


def _filtered(request):
    rows = Job.objects.order_by("id")
    status = request.GET.get("status")
    if status:
        # Each comma-separated token is validated on its own so `unknown status`
        # is unambiguous about which one was bad.
        statuses = [parse_status(token) for token in status.split(",")]
        rows = rows.filter(status__in=statuses)
    priority = request.GET.get("priority")
    if priority:
        rows = rows.filter(priority=clean_priority(priority))
    customer_id = request.GET.get("customer_id")
    if customer_id is not None:
        rows = rows.filter(customer_id=customer_id) if customer_id.isdigit() else rows.none()
    query = request.GET.get("q")
    if query:
        rows = rows.filter(title__icontains=query)
    return rows


class JobList(ApiView):
    def get(self, request):
        return json_response(paginate(request, _filtered(request), job_payload))

    def post(self, request):
        job = create_job(self.body(request))
        return json_response(job_detail_payload(job), status=201)


class JobDetail(ApiView):
    def get(self, request, pk):
        return json_response(job_detail_payload(self.lookup(Job, pk, "job")))

    def patch(self, request, pk):
        job = self.lookup(Job, pk, "job")
        return json_response(job_detail_payload(update_job(job, self.body(request))))

    def delete(self, request, pk):
        delete_job(self.lookup(Job, pk, "job"))
        return HttpResponse(status=204)


class JobTransition(ApiView):
    def post(self, request, pk):
        job = self.lookup(Job, pk, "job")
        transition_job(job, self.body(request).get("status"))
        return json_response(job_detail_payload(job))
