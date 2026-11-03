from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from acme_core import DomainError
from records.models import InvoiceRecord, Job
from records.services.invoicing import invoice_job


@login_required
def index(request):
    rows = InvoiceRecord.objects.select_related("job", "job__customer").order_by("-id")
    page = Paginator(rows, 25).get_page(request.GET.get("page"))
    return render(request, "web/invoices/index.html", {"page": page})


@login_required
def detail(request, pk):
    record = get_object_or_404(
        InvoiceRecord.objects.select_related("job", "job__customer"), pk=pk
    )
    return render(request, "web/invoices/detail.html", {"record": record})


@login_required
@require_POST
def create(request, job_id):
    job = get_object_or_404(Job, pk=job_id)
    try:
        record = invoice_job(job)
    except DomainError as exc:
        messages.error(request, exc.message)
        return redirect("web:job_detail", job.pk)
    messages.success(request, "invoice recorded; the job is closed out")
    return redirect("web:invoice_detail", record.pk)
