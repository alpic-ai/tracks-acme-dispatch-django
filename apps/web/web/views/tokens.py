from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import ApiToken
from acme_core import ValidationFailed
from acme_core.validation import clean_text
from web.auth import admin_required

ISSUED_KEY = "issued_token"


@admin_required
def index(request):
    return render(
        request,
        "web/tokens.html",
        {
            "tokens": ApiToken.objects.select_related("user").order_by("id"),
            "users": get_user_model().objects.filter(is_active=True).order_by("email"),
            # Popped, so the plaintext survives exactly one page load.
            "issued": request.session.pop(ISSUED_KEY, None),
            "errors": {},
        },
    )


@admin_required
@require_POST
def issue(request):
    user = get_object_or_404(get_user_model(), pk=request.POST.get("user"))
    try:
        name = clean_text(request.POST.get("name"), label="name", max_length=80)
    except ValidationFailed as exc:
        return render(
            request,
            "web/tokens.html",
            {
                "tokens": ApiToken.objects.select_related("user").order_by("id"),
                "users": get_user_model().objects.filter(is_active=True).order_by("email"),
                "issued": None,
                "errors": {"name": exc.message},
            },
            status=400,
        )
    _, plaintext = ApiToken.objects.issue(user, name)
    request.session[ISSUED_KEY] = plaintext
    messages.success(
        request, f"token issued for {user.email} — copy it now, it will not be shown again"
    )
    return redirect("web:tokens")


@admin_required
@require_POST
def delete(request, pk):
    token = get_object_or_404(ApiToken, pk=pk)
    token.delete()
    messages.success(request, f"token “{token.name}” revoked")
    return redirect("web:tokens")
