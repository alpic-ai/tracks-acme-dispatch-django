from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from acme_core import ValidationFailed
from records.models import Customer
from records.services.customers import create_customer, delete_customer, update_customer
from web.params import text_field

FIELDS = ("name", "contact_email", "phone", "service_address", "notes")


def _payload(post):
    return {field: text_field(post, field) for field in FIELDS}


def _values(customer):
    return {field: getattr(customer, field) or "" for field in FIELDS}


@login_required
def index(request):
    rows = Customer.objects.order_by("name")
    query = request.GET.get("q", "").strip()
    if query:
        rows = rows.filter(Q(name__icontains=query) | Q(service_address__icontains=query))
    page = Paginator(rows, 25).get_page(request.GET.get("page"))
    return render(request, "web/customers/index.html", {"page": page, "query": query})


@login_required
def detail(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    return render(
        request,
        "web/customers/detail.html",
        {"customer": customer, "jobs": customer.jobs.order_by("-id")},
    )


@login_required
def new(request):
    errors, values = {}, dict.fromkeys(FIELDS, "")
    if request.method == "POST":
        try:
            customer = create_customer(_payload(request.POST))
            messages.success(request, f"customer “{customer.name}” added")
            return redirect("web:customer_detail", customer.pk)
        except ValidationFailed as exc:
            errors = exc.fields or {"name": exc.message}
            values = _payload(request.POST)
    return render(
        request,
        "web/customers/form.html",
        {"errors": errors, "values": values, "customer": None},
        status=400 if errors else 200,
    )


@login_required
def edit(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    errors, values = {}, _values(customer)
    if request.method == "POST":
        try:
            update_customer(customer, _payload(request.POST))
            messages.success(request, "customer updated")
            return redirect("web:customer_detail", customer.pk)
        except ValidationFailed as exc:
            errors = exc.fields or {"name": exc.message}
            values = _payload(request.POST)
    return render(
        request,
        "web/customers/form.html",
        {"errors": errors, "values": values, "customer": customer},
        status=400 if errors else 200,
    )


@login_required
@require_POST
def delete(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    try:
        delete_customer(customer)
    except ValidationFailed as exc:
        messages.error(request, exc.message)
        return redirect("web:customer_detail", customer.pk)
    messages.success(request, f"customer “{customer.name}” deleted")
    return redirect("web:customers")
