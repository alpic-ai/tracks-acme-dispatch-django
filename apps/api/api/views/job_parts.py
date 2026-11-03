from django.http import HttpResponse

from api.errors import json_response
from api.serializers import job_part_payload
from api.views.base import ApiView
from records.models import Job, JobPart
from records.services.inventory import add_job_part, remove_job_part


class JobPartCreate(ApiView):
    def post(self, request, pk):
        job = self.lookup(Job, pk, "job")
        job_part = add_job_part(job, self.body(request))
        return json_response(job_part_payload(job_part), status=201)


class JobPartDetail(ApiView):
    def delete(self, request, pk):
        remove_job_part(self.lookup(JobPart, pk, "job part"))
        return HttpResponse(status=204)
