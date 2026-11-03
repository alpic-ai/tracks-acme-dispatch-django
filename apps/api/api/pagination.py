from acme_core import ValidationFailed

DEFAULT_PER_PAGE = 20
MAX_PER_PAGE = 100


def _positive_int(raw):
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return None
    return value if value > 0 else None


def paginate(request, queryset, serialize):
    page = _positive_int(request.GET.get("page", "1"))
    per_page = _positive_int(request.GET.get("per_page", str(DEFAULT_PER_PAGE)))
    if page is None or per_page is None:
        raise ValidationFailed("page and per_page must be positive integers")
    per_page = min(per_page, MAX_PER_PAGE)
    offset = (page - 1) * per_page
    return {
        "items": [serialize(row) for row in queryset[offset : offset + per_page]],
        "page": page,
        "per_page": per_page,
        "total": queryset.count(),
    }
