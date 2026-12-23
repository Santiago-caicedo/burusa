"""Lecturas económicas. Ninguna función modifica datos."""
from collections import defaultdict
from decimal import Decimal

from django.db.models import Sum

from apps.core.models import PaymentMethod
from apps.inventory.models import StockMovement
from apps.orders.models import Order, OrderLine, Payment
from apps.purchases.models import Purchase

from .models import CashAccount, Expense


def _sum(queryset, field):
    return queryset.aggregate(total=Sum(field))["total"] or 0


def percent(part, whole):
    return None if not whole or part is None else Decimal(part) / Decimal(whole) * 100


def finished_orders(period):
    """La venta se reconoce el día en que se confirma la entrega."""
    start, end = period.bounds
    return Order.objects.filter(status=Order.Status.FINISHED, finished_at__gte=start, finished_at__lt=end)


def costs_by_order(orders):
    """{id de pedido: costo}, con None cuando algo salió sin costo conocido."""
    ids = list(orders.values_list("pk", flat=True))
    costs = dict.fromkeys(ids)
    movements = StockMovement.objects.filter(source_type="order", source_id__in=ids)
    for order_id, quantity, unit_cost in movements.values_list("source_id", "quantity", "unit_cost"):
        costs.setdefault(order_id, None)
        if unit_cost is None:
            costs[order_id] = "unknown"
        elif costs[order_id] != "unknown":
            costs[order_id] = (costs[order_id] or Decimal("0")) + abs(quantity) * unit_cost
    return {pk: None if cost == "unknown" else cost for pk, cost in costs.items()}


def period_summary(period):
    orders = finished_orders(period)
    totals = orders.aggregate(Sum("subtotal"), Sum("discount"), Sum("delivery_fee"))
    sales = (totals["subtotal__sum"] or 0) - (totals["discount__sum"] or 0)
    costs = costs_by_order(orders)
    without_cost = sum(cost is None for cost in costs.values())
    cost = None if without_cost else sum(costs.values(), Decimal("0"))
    dates = (period.start, period.end)
    delivery_fees = totals["delivery_fee__sum"] or 0
    expenses = _sum(Expense.objects.filter(date__range=dates), "amount")
    gross = None if cost is None else sales - cost
    count = len(costs)
    cookies = _sum(OrderLine.objects.filter(order__in=orders), "quantity")
    return {
        "count": count, "sales": sales, "cookies": cookies, "ticket": sales / count if count else 0,
        "cost": cost, "without_cost": without_cost, "gross": gross, "margin": percent(gross, sales),
        "delivery_fees": delivery_fees, "expenses": expenses,
        "result": None if gross is None else gross + delivery_fees - expenses,
        "collected": _sum(Payment.objects.filter(is_reversed=False, date__range=dates), "amount"),
        "purchases": _sum(Purchase.objects.filter(is_void=False, date__range=dates), "total"),
    }


def cash_balances():
    """Base + cobros − compras − gastos, por cada medio de pago."""

    def by_method(queryset, field):
        return dict(queryset.order_by().values_list("method").annotate(Sum(field)))

    opening = dict(CashAccount.objects.values_list("method", "opening_balance"))
    collected = by_method(Payment.objects.filter(is_reversed=False), "amount")
    purchases = by_method(Purchase.objects.filter(is_void=False), "total")
    expenses = by_method(Expense.objects.all(), "amount")
    rows = []
    for method, label in PaymentMethod.choices:
        row = {
            "method": method, "label": label, "opening": opening.get(method, 0),
            "collected": collected.get(method, 0), "purchases": purchases.get(method, 0),
            "expenses": expenses.get(method, 0),
        }
        row["balance"] = row["opening"] + row["collected"] - row["purchases"] - row["expenses"]
        rows.append(row)
    return rows


def units_by_flavor(period):
    units = defaultdict(int)
    lines = OrderLine.objects.filter(order__in=finished_orders(period))
    for flavor_id, quantity in lines.order_by().values_list("flavor_id").annotate(Sum("quantity")):
        units[flavor_id] = quantity
    return units
