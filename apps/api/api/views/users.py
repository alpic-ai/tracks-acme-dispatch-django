from django.contrib.auth import get_user_model
from django.http import HttpResponse

from accounts.services import create_user, delete_user, update_user
from acme_core.users import clean_role
from api.errors import json_response
from api.pagination import paginate
from api.serializers import user_payload
from api.views.base import ApiView, boolean_param

ALL_METHODS = ("GET", "POST", "PATCH", "DELETE")


class UserList(ApiView):
    admin_methods = ALL_METHODS

    def get(self, request):
        rows = get_user_model().objects.order_by("id")
        role = request.GET.get("role")
        if role:
            rows = rows.filter(role=clean_role(role))
        is_active = boolean_param(request, "is_active")
        if is_active is not None:
            rows = rows.filter(is_active=is_active)
        return json_response(paginate(request, rows, user_payload))

    def post(self, request):
        user = create_user(self.body(request))
        return json_response(user_payload(user), status=201)


class UserDetail(ApiView):
    admin_methods = ALL_METHODS

    def get(self, request, pk):
        return json_response(user_payload(self.lookup(get_user_model(), pk, "user")))

    def patch(self, request, pk):
        target = self.lookup(get_user_model(), pk, "user")
        return json_response(
            user_payload(update_user(request.api_user, target, self.body(request)))
        )

    def delete(self, request, pk):
        delete_user(request.api_user, self.lookup(get_user_model(), pk, "user"))
        return HttpResponse(status=204)
