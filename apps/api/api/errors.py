import json

from django.http import HttpResponse

HTTP_STATUS = {
    "unauthorized": 401,
    "forbidden": 403,
    "not_found": 404,
    "validation_failed": 400,
    "invalid_transition": 409,
    "schedule_conflict": 409,
    "insufficient_stock": 409,
}


class NotFound(Exception):
    def __init__(self, message="not found"):
        self.message = message


class Unauthorized(Exception):
    pass


class Forbidden(Exception):
    pass


def json_response(payload, status=200):
    return HttpResponse(
        json.dumps(payload, separators=(",", ":"), ensure_ascii=False),
        content_type="application/json",
        status=status,
    )


def error_response(code, message, *, fields=None):
    error = {"code": code, "message": message}
    if fields:
        error["fields"] = fields
    return json_response({"error": error}, status=HTTP_STATUS[code])
