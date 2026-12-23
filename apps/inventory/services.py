"""Única puerta de entrada para modificar inventario.

Físico = suma de movimientos. Disponible = físico − reservado.
Cada función bloquea la fila de saldo (SELECT ... FOR UPDATE) en PostgreSQL.
"""
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum

from apps.core.exceptions import DomainError, ShortageError

from .models import Item, StockBalance, StockMovement

STEP = Decimal("0.001")
COST_STEP = Decimal("0.000001")
ZERO = Decimal("0")


def quantize(value):
    return Decimal(value).quantize(STEP)


def lock_balances(item_ids):
    """Bloquea saldos siempre en el mismo orden para evitar interbloqueos."""
    rows = StockBalance.objects.select_for_update().filter(item_id__in=set(item_ids)).order_by("item_id")
    return {row.item_id: row for row in rows}


@transaction.atomic
def record_movement(
    *, item, quantity, kind, key, user, unit_cost=None, reason="",
    source_type="", source_id=None, from_reserved=ZERO, reverses=None,
):
    """Registra una entrada (+) o salida (−). Repetir la misma `key` no duplica el efecto."""
    quantity = quantize(quantity)
    if quantity == 0:
        raise DomainError("La cantidad debe ser distinta de cero.")

    if unit_cost is not None:
        unit_cost = Decimal(unit_cost).quantize(COST_STEP)
    balance = lock_balances([item.pk])[item.pk]
    existing = StockMovement.objects.filter(event_key=key).first()
    if existing:
        if (existing.item_id, existing.quantity, existing.kind) != (item.pk, quantity, kind):
            raise DomainError("Esta operación ya se registró con datos diferentes.")
        return existing

    new_on_hand = balance.on_hand + quantity
    new_reserved = balance.reserved - from_reserved
    if quantity < 0 and new_on_hand < new_reserved:
        needed = -quantity
        usable = balance.available + from_reserved
        raise ShortageError(
            [{"item": item, "required": needed, "available": usable, "missing": needed - usable}]
        )

    if quantity > 0:
        if unit_cost is None:
            unit_cost = balance.avg_cost
        if balance.on_hand == 0:
            balance.avg_cost = unit_cost
        elif balance.avg_cost is not None and unit_cost is not None:
            total = balance.on_hand * balance.avg_cost + quantity * unit_cost
            balance.avg_cost = (total / new_on_hand).quantize(COST_STEP)
        else:
            balance.avg_cost = None  # Mezclar con costo desconocido deja el promedio desconocido.
    elif reverses is not None and unit_cost is not None and balance.avg_cost is not None and new_on_hand > 0:
        # Reversar una entrada retira también su valor del promedio.
        remaining = balance.on_hand * balance.avg_cost + quantity * unit_cost
        balance.avg_cost = max(remaining / new_on_hand, ZERO).quantize(COST_STEP)
    elif reverses is None:
        unit_cost = balance.avg_cost

    balance.on_hand, balance.reserved = new_on_hand, new_reserved
    balance.save()
    return StockMovement.objects.create(
        event_key=key, item=item, kind=kind, quantity=quantity, unit_cost=unit_cost,
        balance_after=new_on_hand, reason=reason, source_type=source_type, source_id=source_id,
        reverses=reverses, user=user,
    )


@transaction.atomic
def reverse_movement(movement, *, user, reason):
    if hasattr(movement, "reversed_by"):
        raise DomainError("Este movimiento ya fue reversado.")
    return record_movement(
        item=movement.item, quantity=-movement.quantity, kind=StockMovement.Kind.REVERSAL,
        key=f"reversal:{movement.pk}", user=user, unit_cost=movement.unit_cost, reason=reason,
        source_type=movement.source_type, source_id=movement.source_id, reverses=movement,
    )


def find_shortages(requirements):
    """`requirements`: {item: cantidad}. Devuelve lo que falta frente al disponible."""
    balances = StockBalance.objects.in_bulk([item.pk for item in requirements])
    shortages = []
    for item, required in requirements.items():
        available = balances[item.pk].available
        if required > available:
            shortages.append(
                {"item": item, "required": required, "available": available, "missing": required - available}
            )
    return shortages


@transaction.atomic
def reserve(requirements):
    """Reserva todo o nada."""
    balances = lock_balances([item.pk for item in requirements])
    shortages = find_shortages(requirements)
    if shortages:
        raise ShortageError(shortages)
    for item, quantity in requirements.items():
        balances[item.pk].reserved += quantity
        balances[item.pk].save(update_fields=["reserved"])


@transaction.atomic
def release(item, quantity):
    balance = lock_balances([item.pk])[item.pk]
    balance.reserved -= quantity
    balance.save(update_fields=["reserved"])


def reconcile():
    """Artículos cuyo saldo no coincide con la suma de sus movimientos."""
    items = Item.objects.select_related("balance").annotate(ledger=Sum("movements__quantity"))
    return [item for item in items if (item.ledger or ZERO) != item.balance.on_hand]
