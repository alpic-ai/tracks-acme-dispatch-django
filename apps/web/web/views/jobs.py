from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from acme_core import DomainError, JobStatus, ValidationFailed
from acme_core.jobs import SCHEDULABLE_STATUSES, allowed_transitions, is_terminal
from records.models import Customer, Job, JobPart, Part
from records.services.inventory import add_job_part, remove_job_part
from records.services.jobs import create_job, delete_job, transition_job, update_job
from web.params import int_field, text_field

STATUSES = [status.value for status in JobStatus]


def _payload(post):
    return {
        "customer_id": int_field(post, "customer_id"),
        "title": text_field(post, "title"),
        "description": text_field(post, "description"),
        "priority": post.get("priority", "normal"),
    }


def _form_context(values, errors, job):
    return {
        "values": values,
        "errors": errors,
        "job": job,
        "customers": Customer.objects.order_by("name"),
        "priorities": ["low", "normal", "urgent"],
    }


@login_required
def index(request):
    rows = Job.objects.select_related("customer").order_by("-id")
    status = request.GET.get("status", "")
    if status in STATUSES:
        rows = rows.filter(status=status)
    priority = request.GET.get("priority", "")
    if priority:
        rows = rows.filter(priority=priority)
    customer_id = request.GET.get("customer_id", "")
    if customer_id.isdigit():
        rows = rows.filter(customer_id=customer_id)
    query = request.GET.get("q", "").strip()
    if query:
        rows = rows.filter(title__icontains=query)
    page = Paginator(rows, 25).get_page(request.GET.get("page"))
    return render(
        request,
        "web/jobs/index.html",
        {
            "page": page,
            "statuses": STATUSES,
            "status": status,
            "priority": priority,
            "priorities": ["low", "normal", "urgent"],
            "query": query,
        },
    )


@login_required
def detail(request, pk):
    job = get_object_or_404(Job.objects.select_related("customer"), pk=pk)
    current = JobStatus(job.status)
    moves = [
        status.value
        for status in sorted(allowed_transitions(current))
        if status is not JobStatus.INVOICED
    ]
    return render(
        request,
        "web/jobs/detail.html",
        {
            "job": job,
            "moves": moves,
            "appointments": job.appointments.select_related("technician").order_by(
                "scheduled_start", "id"
            ),
            "job_parts": job.job_parts.select_related("part").order_by("id"),
            "invoice_record": getattr(job, "invoice_record", None),
            "can_invoice": current is JobStatus.COMPLETED,
            "accepts_appointments": current in SCHEDULABLE_STATUSES,
            "accepts_parts": not is_terminal(current),
            "parts": Part.objects.select_related("stock_level").order_by("sku"),
        },
    )


@login_required
def new(request):
    errors, values = (
        {},
        {
            "customer_id": request.GET.get("customer", ""),
            "title": "",
            "description": "",
            "priority": "normal",
        },
    )
    if request.method == "POST":
        try:
            job = create_job(_payload(request.POST))
            messages.success(request, "job opened")
            return redirect("web:job_detail", job.pk)
        except ValidationFailed as exc:
            errors = exc.fields or {"title": exc.message}
            values = request.POST
    return render(
        request,
        "web/jobs/form.html",
        _form_context(values, errors, None),
        status=400 if errors else 200,
    )


@login_required
def edit(request, pk):
    job = get_object_or_404(Job, pk=pk)
    errors = {}
    values = {
        "customer_id": job.customer_id,
        "title": job.title,
        "description": job.description or "",
        "priority": job.priority,
    }
    if request.method == "POST":
        try:
            update_job(job, _payload(request.POST))
            messages.success(request, "job updated")
            return redirect("web:job_detail", job.pk)
        except ValidationFailed as exc:
            errors = exc.fields or {"title": exc.message}
            values = request.POST
    return render(
        request,
        "web/jobs/form.html",
        _form_context(values, errors, job),
        status=400 if errors else 200,
    )


@login_required
@require_POST
def transition(request, pk):
    job = get_object_or_404(Job, pk=pk)
    try:
        transition_job(job, request.POST.get("status"))
        messages.success(request, f"job moved to {job.status}")
    except DomainError as exc:
        messages.error(request, exc.message)
    return redirect("web:job_detail", job.pk)


@login_required
@require_POST
def add_part(request, pk):
    job = get_object_or_404(Job, pk=pk)
    try:
        job_part = add_job_part(
            job,
            {
                "part_id": int_field(request.POST, "part_id"),
                "quantity": int_field(request.POST, "quantity"),
            },
        )
        messages.success(request, f"recorded {job_part.quantity} x {job_part.part.sku}")
    except DomainError as exc:
        messages.error(request, exc.message)
    return redirect("web:job_detail", job.pk)


@login_required
@require_POST
def remove_part(request, pk):
    job_part = get_object_or_404(JobPart, pk=pk)
    try:
        remove_job_part(job_part)
        messages.success(request, f"{job_part.part.sku} returned to stock")
    except DomainError as exc:
        messages.error(request, exc.message)
    return redirect("web:job_detail", job_part.job_id)


@login_required
@require_POST
def delete(request, pk):
    job = get_object_or_404(Job, pk=pk)
    try:
        delete_job(job)
    except ValidationFailed as exc:
        messages.error(request, exc.message)
        return redirect("web:job_detail", job.pk)
    messages.success(request, "job deleted")
    return redirect("web:jobs")
