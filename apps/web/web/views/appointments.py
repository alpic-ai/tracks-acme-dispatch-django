from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from acme_core import DomainError
from records.models import Appointment, Job, Technician
from records.services.appointments import (
    create_appointment,
    delete_appointment,
    update_appointment,
)
from web.params import datetime_field, int_field, text_field


def _payload(post, job=None):
    return {
        "job_id": job.pk if job else int_field(post, "job_id"),
        "technician_id": int_field(post, "technician_id"),
        "scheduled_start": datetime_field(post, "scheduled_start"),
        "scheduled_end": datetime_field(post, "scheduled_end"),
        "completion_notes": text_field(post, "completion_notes"),
    }


def _context(job, values, errors, form_error, appointment=None):
    return {
        "job": job,
        "appointment": appointment,
        "values": values,
        "errors": errors,
        "form_error": form_error,
        "technicians": Technician.objects.filter(is_active=True).order_by("name"),
    }


@login_required
def new(request, job_id):
    job = get_object_or_404(Job, pk=job_id)
    errors, form_error = {}, None
    values = {
        "technician_id": "",
        "scheduled_start": "",
        "scheduled_end": "",
        "completion_notes": "",
    }
    if request.method == "POST":
        try:
            create_appointment(_payload(request.POST, job=job))
            messages.success(request, "appointment booked")
            return redirect("web:job_detail", job.pk)
        except DomainError as exc:
            errors, form_error = exc.fields, None if exc.fields else exc.message
            values = request.POST
    return render(
        request,
        "web/appointments/form.html",
        _context(job, values, errors, form_error),
        status=400 if errors or form_error else 200,
    )


@login_required
def edit(request, pk):
    appointment = get_object_or_404(Appointment.objects.select_related("job"), pk=pk)
    errors, form_error = {}, None
    values = {
        "technician_id": appointment.technician_id,
        "scheduled_start": appointment.scheduled_start.strftime("%Y-%m-%dT%H:%M"),
        "scheduled_end": appointment.scheduled_end.strftime("%Y-%m-%dT%H:%M"),
        "completion_notes": appointment.completion_notes or "",
    }
    if request.method == "POST":
        try:
            update_appointment(appointment, _payload(request.POST, job=appointment.job))
            messages.success(request, "appointment updated")
            return redirect("web:job_detail", appointment.job_id)
        except DomainError as exc:
            errors, form_error = exc.fields, None if exc.fields else exc.message
            values = request.POST
    return render(
        request,
        "web/appointments/form.html",
        _context(appointment.job, values, errors, form_error, appointment),
        status=400 if errors or form_error else 200,
    )


@login_required
@require_POST
def delete(request, pk):
    appointment = get_object_or_404(Appointment, pk=pk)
    delete_appointment(appointment)
    messages.success(request, "appointment removed")
    return redirect("web:job_detail", appointment.job_id)
