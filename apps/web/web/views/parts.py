from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from acme_core import DomainError, ValidationFailed
from records.models import Part
from records.services.inventory import adjust_stock, create_part, delete_part, update_part
from web.auth import admin_required
from web.params import int_field, text_field

FIELDS = ("sku", "name", "unit_cost_cents", "unit_price_cents")


def _payload(post):
    return {
        "sku": text_field(post, "sku"),
        "name": text_field(post, "name"),
        "unit_cost_cents": int_field(post, "unit_cost_cents"),
        "unit_price_cents": int_field(post, "unit_price_cents"),
    }


def _form_values(source):
    return {field: source.get(field, "") for field in FIELDS}


@login_required
def index(request):
    rows = Part.objects.select_related("stock_level").order_by("sku")
    query = request.GET.get("q", "").strip()
    if query:
        rows = rows.filter(Q(sku__icontains=query) | Q(name__icontains=query))
    page = Paginator(rows, 25).get_page(request.GET.get("page"))
    return render(request, "web/parts/index.html", {"page": page, "query": query})


@login_required
def detail(request, pk):
    part = get_object_or_404(Part.objects.select_related("stock_level"), pk=pk)
    usage = part.job_parts.select_related("job", "job__customer").order_by("-id")[:20]
    trail = part.stock_level.adjustments.order_by("-id")[:20]
    return render(
        request, "web/parts/detail.html", {"part": part, "usage": usage, "trail": trail}
    )


@login_required
def new(request):
    errors, values = {}, dict.fromkeys(FIELDS, "")
    if request.method == "POST":
        try:
            part = create_part(_payload(request.POST))
            messages.success(request, f"part {part.sku} added; stock starts at zero")
            return redirect("web:part_detail", part.pk)
        except ValidationFailed as exc:
            errors = exc.fields or {"sku": exc.message}
            values = _form_values(request.POST)
    return render(
        request,
        "web/parts/form.html",
        {"errors": errors, "values": values, "part": None},
        status=400 if errors else 200,
    )


@login_required
def edit(request, pk):
    part = get_object_or_404(Part, pk=pk)
    errors = {}
    values = {field: getattr(part, field) for field in FIELDS}
    if request.method == "POST":
        try:
            update_part(part, _payload(request.POST))
            messages.success(request, "part updated")
            return redirect("web:part_detail", part.pk)
        except ValidationFailed as exc:
            errors = exc.fields or {"sku": exc.message}
            values = _form_values(request.POST)
    return render(
        request,
        "web/parts/form.html",
        {"errors": errors, "values": values, "part": part},
        status=400 if errors else 200,
    )


@login_required
@require_POST
def adjust(request, pk):
    part = get_object_or_404(Part, pk=pk)
    try:
        stock = adjust_stock(part, int_field(request.POST, "delta"))
        messages.success(request, f"stock for {part.sku} is now {stock.quantity_on_hand}")
    except DomainError as exc:
        messages.error(request, exc.message)
    return redirect("web:part_detail", part.pk)


@admin_required
@require_POST
def delete(request, pk):
    part = get_object_or_404(Part, pk=pk)
    try:
        delete_part(part)
    except ValidationFailed as exc:
        messages.error(request, exc.message)
        return redirect("web:part_detail", part.pk)
    messages.success(request, f"part {part.sku} deleted")
    return redirect("web:parts")
