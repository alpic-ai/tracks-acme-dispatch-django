from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from acme_core import ValidationFailed
from records.models import Technician
from records.services.technicians import (
    create_technician,
    delete_technician,
    update_technician,
)
from web.auth import admin_required
from web.params import bool_field, int_field, tags_field, text_field


def _payload(post, *, editing):
    payload = {
        "name": text_field(post, "name"),
        "phone": text_field(post, "phone"),
        "skill_tags": tags_field(post, "skill_tags"),
        "hourly_cost_cents": int_field(post, "hourly_cost_cents"),
    }
    if editing:
        payload["is_active"] = bool_field(post, "is_active")
    return payload


def _values(technician):
    return {
        "name": technician.name,
        "phone": technician.phone or "",
        "skill_tags": ", ".join(technician.skill_tags),
        "hourly_cost_cents": technician.hourly_cost_cents,
        "is_active": technician.is_active,
    }


def _form_values(post):
    return {
        "name": post.get("name", ""),
        "phone": post.get("phone", ""),
        "skill_tags": post.get("skill_tags", ""),
        "hourly_cost_cents": post.get("hourly_cost_cents", ""),
        "is_active": post.get("is_active") == "on",
    }


@login_required
def index(request):
    rows = Technician.objects.order_by("name")
    show = request.GET.get("show", "active")
    if show == "active":
        rows = rows.filter(is_active=True)
    elif show == "inactive":
        rows = rows.filter(is_active=False)
    page = Paginator(rows, 25).get_page(request.GET.get("page"))
    return render(request, "web/technicians/index.html", {"page": page, "show": show})


@login_required
def detail(request, pk):
    technician = get_object_or_404(Technician, pk=pk)
    now = timezone.now()
    upcoming = technician.appointments.filter(scheduled_end__gte=now).select_related(
        "job", "job__customer"
    )
    past = (
        technician.appointments.filter(scheduled_end__lt=now)
        .select_related("job", "job__customer")
        .order_by("-scheduled_start", "-id")
    )
    return render(
        request,
        "web/technicians/detail.html",
        {"technician": technician, "upcoming": upcoming, "past": past[:20]},
    )


@login_required
def new(request):
    errors = {}
    values = {
        "name": "",
        "phone": "",
        "skill_tags": "",
        "hourly_cost_cents": "",
        "is_active": True,
    }
    if request.method == "POST":
        try:
            technician = create_technician(_payload(request.POST, editing=False))
            messages.success(request, f"technician {technician.name} added")
            return redirect("web:technician_detail", technician.pk)
        except ValidationFailed as exc:
            errors = exc.fields or {"name": exc.message}
            values = _form_values(request.POST)
    return render(
        request,
        "web/technicians/form.html",
        {"errors": errors, "values": values, "technician": None},
        status=400 if errors else 200,
    )


@login_required
def edit(request, pk):
    technician = get_object_or_404(Technician, pk=pk)
    errors, values = {}, _values(technician)
    if request.method == "POST":
        try:
            update_technician(technician, _payload(request.POST, editing=True))
            messages.success(request, "technician updated")
            return redirect("web:technician_detail", technician.pk)
        except ValidationFailed as exc:
            errors = exc.fields or {"name": exc.message}
            values = _form_values(request.POST)
    return render(
        request,
        "web/technicians/form.html",
        {"errors": errors, "values": values, "technician": technician},
        status=400 if errors else 200,
    )


@admin_required
@require_POST
def delete(request, pk):
    technician = get_object_or_404(Technician, pk=pk)
    try:
        delete_technician(technician)
    except ValidationFailed as exc:
        messages.error(request, exc.message)
        return redirect("web:technician_detail", technician.pk)
    messages.success(request, f"technician {technician.name} deleted")
    return redirect("web:technicians")
