from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def nav_class(context, prefix):
    path = context["request"].path
    if prefix == "/":
        return "current" if path == "/" else ""
    return "current" if path.startswith(prefix) else ""


@register.filter
def cents(value):
    try:
        amount = int(value)
    except (TypeError, ValueError):
        return value
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount) // 100}.{abs(amount) % 100:02d}"
