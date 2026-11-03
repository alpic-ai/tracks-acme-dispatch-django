from django.utils import timezone

from accounts.models import ApiToken
from api.errors import Unauthorized


def authenticate(request):
    header = request.headers.get("Authorization", "")
    scheme, _, credential = header.partition(" ")
    if scheme != "Bearer" or not credential:
        raise Unauthorized
    token = (
        ApiToken.objects.select_related("user")
        .filter(token_hash=ApiToken.digest(credential))
        .first()
    )
    if token is None or not token.user.is_active:
        raise Unauthorized
    ApiToken.objects.filter(pk=token.pk).update(last_used_at=timezone.now())
    return token.user
