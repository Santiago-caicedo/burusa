"""Indicadores del inicio y cálculo de capacidad. Solo lectura."""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from apps.core.models import PaymentMethod
from apps.finance.services import finished_orders, percent, units_by_flavor
from apps.orders.models import Payment
from apps.recipes import services as recipes
from apps.recipes.models import Flavor


def _bars(rows):
    """Agrega a cada (etiqueta, valor) su ancho relativo al mayor."""
    top = max((value for _, value in rows), default=0)
    return [{"label": label, "value": value, "width": round(value / top * 100) if top else 0} for label, value in rows]


def daily_sales(period):
    """Ventas por día; en rangos largos se agrupa por mes para que siga siendo legible."""
    by_month = (period.end - period.start).days > 62
    totals = defaultdict(int)
    for finished_at, subtotal, discount in finished_orders(period).values_list("finished_at", "subtotal", "discount"):
        day = timezone.localtime(finished_at).date()
        totals[day.replace(day=1) if by_month else day] += subtotal - discount
    keys, day = [], period.start.replace(day=1) if by_month else period.start
    while day <= period.end:
        keys.append(day)
        day = (day + timedelta(days=32)).replace(day=1) if by_month else day + timedelta(days=1)
    bars = _bars([(key, totals[key]) for key in keys])
    return {"bars": bars, "by_month": by_month, "has_data": any(totals.values())}


def top_flavors(period, limit=8):
    names = dict(Flavor.objects.values_list("pk", "name"))
    ranked = sorted(units_by_flavor(period).items(), key=lambda row: -row[1])[:limit]
    return _bars([(names[pk], units) for pk, units in ranked])


def collected_by_method(period):
    payments = Payment.objects.filter(is_reversed=False, date__range=(period.start, period.end))
    totals = dict(payments.order_by().values_list("method").annotate(Sum("amount")))
    whole = sum(totals.values())
    return [
        {"method": value, "label": label, "amount": totals.get(value, 0), "share": percent(totals.get(value, 0), whole)}
        for value, label in PaymentMethod.choices
    ]


def capacity(flavor):
    """Cuántas galletas se pueden armar hoy con lo disponible y qué insumo limita.

    Usa solo preparaciones ya hechas. Los sabores comparten insumos: no se deben sumar.
    """
    ready = int(flavor.item.balance.available)
    recipe = recipes.current_recipe(flavor.item)
    if not recipe:
        return {"flavor": flavor, "ready": ready, "possible": None, "limiting": None}
    possible, limiting = None, None
    for line in recipe.lines.select_related("item__balance"):
        count = int(line.item.balance.available * recipe.yield_quantity / line.quantity)
        if possible is None or count < possible:
            possible, limiting = count, line.item
    return {"flavor": flavor, "ready": ready, "possible": possible, "limiting": limiting}


def needs_for(quantities):
    """Capacidad inversa: insumos para {sabor: cantidad}, sumando los compartidos."""
    needs, without_recipe = defaultdict(Decimal), []
    for flavor, quantity in quantities.items():
        recipe = recipes.current_recipe(flavor.item)
        if not recipe:
            without_recipe.append(flavor)
            continue
        for packaging in (False, True):
            for item, amount in recipes.requirements(recipe, quantity, packaging=packaging).items():
                needs[item] += amount
    rows = [
        {"item": item, "required": amount, "available": item.balance.available,
         "missing": max(amount - item.balance.available, 0)}
        for item, amount in sorted(needs.items(), key=lambda row: row[0].name)
    ]
    return rows, without_recipe
