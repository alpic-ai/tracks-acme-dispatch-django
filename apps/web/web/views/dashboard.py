from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import render
from django.utils import timezone

from acme_core import JobStatus, Priority
from records.models import Appointment, Job


@login_required
def index(request):
    counted = dict(Job.objects.values_list("status").annotate(n=Count("id")))
    board = [(status, counted.get(status, 0)) for status in JobStatus]
    urgent = (
        Job.objects.filter(priority=Priority.URGENT)
        .exclude(status__in=[JobStatus.INVOICED, JobStatus.CANCELLED])
        .select_related("customer")
        .order_by("id")
    )
    week_ahead = timezone.now() + timezone.timedelta(days=7)
    upcoming = (
        Appointment.objects.filter(
            scheduled_start__gte=timezone.now(), scheduled_start__lt=week_ahead
        )
        .select_related("technician", "job", "job__customer")
        .order_by("scheduled_start", "id")[:10]
    )
    return render(
        request,
        "web/dashboard.html",
        {
            "board": board,
            "total": sum(counted.values()),
            "urgent": urgent,
            "upcoming": upcoming,
        },
    )
