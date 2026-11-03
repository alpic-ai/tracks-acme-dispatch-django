"""Turn POSTed strings into the payloads the record services expect.

There is deliberately no validation here: a value that does not parse is passed
through untouched so the domain rules produce the message, the same one the API
would give.
"""


def text_field(post, name):
    return post.get(name, "")


def int_field(post, name):
    raw = post.get(name, "").strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return raw


def bool_field(post, name):
    return post.get(name) == "on"


def datetime_field(post, name):
    raw = post.get(name, "").strip()
    if not raw:
        return None
    # datetime-local inputs carry no zone; the whole product runs on UTC, and
    # the form labels say so.
    if "T" in raw and not raw.endswith("Z") and "+" not in raw:
        return raw + "Z"
    return raw


def tags_field(post, name):
    raw = post.get(name, "")
    return [part for part in raw.split(",") if part.strip()]
