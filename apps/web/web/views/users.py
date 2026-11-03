from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.services import create_user, delete_user, update_user
from acme_core import ValidationFailed
from web.auth import admin_required
from web.params import bool_field, text_field


def _password_field(post):
    # A blank field means "leave it as is" on both create and edit; only a
    # non-empty value reaches the service, which does the real validation.
    password = post.get("password", "")
    return {"password": password} if password else {}


@admin_required
def index(request):
    rows = get_user_model().objects.order_by("email")
    return render(request, "web/users/index.html", {"rows": rows})


@admin_required
def new(request):
    errors = {}
    values = {"email": "", "name": "", "role": "dispatcher"}
    if request.method == "POST":
        values = {
            "email": request.POST.get("email", ""),
            "name": request.POST.get("name", ""),
            "role": request.POST.get("role", "dispatcher"),
        }
        try:
            user = create_user(
                {
                    "email": text_field(request.POST, "email"),
                    "name": text_field(request.POST, "name"),
                    "role": request.POST.get("role", "dispatcher"),
                    **_password_field(request.POST),
                }
            )
            messages.success(request, f"account created for {user.email}")
            return redirect("web:users")
        except ValidationFailed as exc:
            errors = exc.fields or {"email": exc.message}
    return render(
        request,
        "web/users/form.html",
        {"errors": errors, "values": values, "account": None},
        status=400 if errors else 200,
    )


@admin_required
def edit(request, pk):
    account = get_object_or_404(get_user_model(), pk=pk)
    errors = {}
    values = {
        "email": account.email,
        "name": account.name,
        "role": account.role,
        "is_active": account.is_active,
    }
    own_account = account.pk == request.user.pk
    if request.method == "POST":
        # The form hides the role and active switches on your own account; the
        # services would refuse them anyway, but there is no point offering it.
        role = account.role if own_account else request.POST.get("role", account.role)
        is_active = account.is_active if own_account else bool_field(request.POST, "is_active")
        values = {
            "email": request.POST.get("email", ""),
            "name": request.POST.get("name", ""),
            "role": role,
            "is_active": is_active,
        }
        try:
            update_user(
                request.user,
                account,
                {
                    "email": text_field(request.POST, "email"),
                    "name": text_field(request.POST, "name"),
                    "role": role,
                    "is_active": is_active,
                    **_password_field(request.POST),
                },
            )
            messages.success(request, "account updated")
            return redirect("web:users")
        except ValidationFailed as exc:
            errors = exc.fields or {"email": exc.message}
    return render(
        request,
        "web/users/form.html",
        {"errors": errors, "values": values, "account": account, "own_account": own_account},
        status=400 if errors else 200,
    )


@admin_required
@require_POST
def delete(request, pk):
    account = get_object_or_404(get_user_model(), pk=pk)
    # The API allows self-deletion when you are covered by another admin; the
    # web UI refuses it outright rather than logging you out mid-click.
    if account.pk == request.user.pk:
        messages.error(request, "you cannot delete your own account here")
        return redirect("web:users")
    try:
        delete_user(request.user, account)
    except ValidationFailed as exc:
        messages.error(request, exc.message)
        return redirect("web:users")
    messages.success(request, f"account {account.email} removed")
    return redirect("web:users")
