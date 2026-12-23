from django.db import transaction

from apps.core.exceptions import DomainError
from apps.inventory import services as stock
from apps.inventory.models import StockMovement

from .models import Purchase, PurchaseLine


@transaction.atomic
def register_purchase(*, purchase, lines, user, token):
    """Guarda la compra y da entrada al inventario una sola vez por `token`."""
    existing = Purchase.objects.filter(token=token).first()
    if existing:
        return existing
    purchase.token, purchase.user = token, user
    purchase.total = sum(line["total"] for line in lines)
    purchase.save()
    stock.lock_balances([line["item"].pk for line in lines])
    for data in lines:
        unit = data.get("presentation")
        line = PurchaseLine.objects.create(
            purchase=purchase, item=data["item"], presentation=unit, quantity=data["quantity"],
            factor=unit.factor if unit else 1, total=data["total"],
        )
        base = stock.quantize(line.base_quantity)
        stock.record_movement(
            item=line.item, quantity=base, kind=StockMovement.Kind.PURCHASE, unit_cost=line.total / base,
            key=f"purchase:{purchase.pk}:{line.pk}", user=user, reason=purchase.code,
            source_type="purchase", source_id=purchase.pk,
        )
    return purchase


@transaction.atomic
def void_purchase(purchase, *, user, reason):
    """Anula la compra reversando sus entradas. Falla completa si algo ya se consumió."""
    purchase = Purchase.objects.select_for_update().get(pk=purchase.pk)
    if purchase.is_void:
        raise DomainError("Esta compra ya está anulada.")
    if not reason:
        raise DomainError("Escribe el motivo de la anulación.")
    movements = StockMovement.objects.filter(
        source_type="purchase", source_id=purchase.pk, kind=StockMovement.Kind.PURCHASE
    ).select_related("item").order_by("item_id")
    for movement in movements:
        stock.reverse_movement(movement, user=user, reason=f"Anulación {purchase.code}")
    purchase.is_void, purchase.void_reason = True, reason
    purchase.save()
    return purchase
