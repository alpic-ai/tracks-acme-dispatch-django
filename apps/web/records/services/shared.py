from acme_core.errors import ValidationFailed


def merged(instance, payload, fields):
    """The full field set a PATCH leaves behind: stored values overlaid with
    whatever keys the caller sent, explicit nulls included."""
    data = {field: getattr(instance, field) for field in fields}
    data.update({key: payload[key] for key in payload if key in fields})
    return data


def resolve(model, value, label):
    """Look up a related id from a request body. Anything that is not the id of
    an existing row — wrong type included — reads as the same missing reference.

    A bad id in the URL path is a 404 (the route points at nothing); a bad id
    in the body is a 400 (the caller's input is wrong) — this is the body case.
    """
    field = f"{label}_id"
    if isinstance(value, bool) or not isinstance(value, int):
        raise_must_exist(field)
    try:
        return model.objects.get(pk=value)
    except model.DoesNotExist:
        raise_must_exist(field)


def raise_must_exist(field):
    raise ValidationFailed(f"{field} must exist", fields={field: "must exist"})
