import json

from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from acme_core import DomainError, Role, ValidationFailed
from api.auth import authenticate
from api.errors import Forbidden, NotFound, Unauthorized, error_response


@method_decorator(csrf_exempt, name="dispatch")
class ApiView(View):
    admin_methods = ()

    def dispatch(self, request, *args, **kwargs):
        try:
            request.api_user = authenticate(request)
            if request.method in self.admin_methods and request.api_user.role != Role.ADMIN:
                raise Forbidden
            return super().dispatch(request, *args, **kwargs)
        except Unauthorized:
            return error_response("unauthorized", "invalid or missing token")
        except Forbidden:
            return error_response("forbidden", "admin access required")
        except NotFound as exc:
            return error_response("not_found", exc.message)
        except DomainError as exc:
            return error_response(exc.code, exc.message, fields=exc.fields or None)

    def http_method_not_allowed(self, request, *args, **kwargs):
        # The route/method pairs in the contract are the whole surface; anything
        # else does not exist.
        raise NotFound()

    def body(self, request):
        if not request.body:
            return {}
        content_type = request.content_type.split(";")[0].strip()
        if content_type != "application/json":
            raise ValidationFailed("requests must be application/json")
        try:
            payload = json.loads(request.body)
        except ValueError:
            raise ValidationFailed("invalid request body") from None
        if not isinstance(payload, dict):
            raise ValidationFailed("invalid request body")
        return payload

    def lookup(self, model, pk, label):
        try:
            return model.objects.get(pk=pk)
        except model.DoesNotExist:
            raise NotFound(f"{label} not found") from None


def boolean_param(request, name):
    """A boolean filter takes exactly `true` or `false`; anything else is an
    error rather than a guess. Absent means unfiltered."""
    raw = request.GET.get(name)
    if raw is None:
        return None
    if raw not in ("true", "false"):
        raise ValidationFailed(f"{name} must be true or false")
    return raw == "true"


@csrf_exempt
def fallback(request, *args, **kwargs):
    try:
        authenticate(request)
    except Unauthorized:
        return error_response("unauthorized", "invalid or missing token")
    return error_response("not_found", "not found")
