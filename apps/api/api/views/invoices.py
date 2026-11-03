from api.errors import json_response
from api.pagination import paginate
from api.serializers import invoice_record_payload
from api.views.base import ApiView
from records.models import InvoiceRecord, Job
from records.services.invoicing import invoice_job


class JobInvoice(ApiView):
    def post(self, request, pk):
        job = self.lookup(Job, pk, "job")
        record = invoice_job(job)
        return json_response(invoice_record_payload(record), status=201)


class InvoiceRecordList(ApiView):
    def get(self, request):
        rows = InvoiceRecord.objects.order_by("id")
        job_id = request.GET.get("job_id")
        if job_id is not None:
            rows = rows.filter(job_id=job_id) if job_id.isdigit() else rows.none()
        customer_id = request.GET.get("customer_id")
        if customer_id is not None:
            rows = (
                rows.filter(job__customer_id=customer_id)
                if customer_id.isdigit()
                else rows.none()
            )
        return json_response(paginate(request, rows, invoice_record_payload))


class InvoiceRecordDetail(ApiView):
    def get(self, request, pk):
        return json_response(
            invoice_record_payload(self.lookup(InvoiceRecord, pk, "invoice record"))
        )
