from decimal import Decimal

from django import template
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def cop(value):
    """12500 -> $12.500. Un costo desconocido se muestra como tal, nunca como cero."""
    if value is None or value == "":
        return "Sin costo"
    number = int(Decimal(value).quantize(Decimal("1")))
    text = f"{abs(number):,}".replace(",", ".")
    return f"−${text}" if number < 0 else f"${text}"


@register.filter
def unit_cop(value):
    """Costo por unidad base, con dos decimales cuando hacen falta."""
    if value is None or value == "":
        return "Sin costo"
    value = Decimal(value)
    if value == value.to_integral_value() or abs(value) >= 1000:
        return cop(value)
    return "$" + f"{value:,.2f}".translate(str.maketrans(",.", ".,"))


@register.filter
def qty(value):
    """1500.000 -> 1.500 ; 3.500 -> 3,5"""
    if value is None or value == "":
        return "—"
    text = f"{Decimal(value):,.3f}".rstrip("0").rstrip(".")
    return text.translate(str.maketrans(",.", ".,"))


@register.filter
def pct(value):
    return "—" if value is None else f"{Decimal(value):.0f}%"


@register.filter
def margin_class(value):
    """Mismos cortes del prototipo: 50% o más bien, 35% o más regular."""
    if value is None:
        return "muted"
    return "good" if value >= 50 else "warn" if value >= 35 else "bad"


@register.simple_tag(takes_context=True)
def nav(context, namespace):
    match = getattr(context.get("request"), "resolver_match", None)
    return mark_safe('aria-current="page"') if match and match.namespace == namespace else ""


@register.simple_tag(takes_context=True)
def query(context, **changes):
    params = context["request"].GET.copy()
    for key, value in changes.items():
        params[key] = value
    return params.urlencode()
