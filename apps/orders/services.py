"""Ciclo de vida del pedido.

RECIBIDO → CONFIRMADO (reserva) → EN_PREPARACION (hornea) → DESPACHADO (consume) → FINALIZADO
Cancelar libera lo reservado; lo que ya se horneó queda como galleta disponible.
"""
import uuid
from collections import defaultdict
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import DomainError
from apps.inventory import services as stock
from apps.inventory.models import StockMovement
from apps.production.services import run_production
from apps.recipes import services as recipes

from .models import Order, OrderLine, OrderPackaging, OrderRequirement, OrderStateChange, Payment

Status = Order.Status
Kind = OrderRequirement.Kind

TRANSITIONS = {
    Status.RECEIVED: {Status.CONFIRMED, Status.CANCELLED},
    Status.CONFIRMED: {Status.PREPARING, Status.CANCELLED},
    Status.PREPARING: {Status.DISPATCHED, Status.CANCELLED},
    Status.DISPATCHED: {Status.FINISHED},
    Status.FINISHED: set(),
    Status.CANCELLED: set(),
}


def _lock(order, target=None):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if target and target not in TRANSITIONS[order.status]:
        raise DomainError(
            f"{order.code} está {order.get_status_display().lower()} y no puede pasar a "
            f"{Status(target).label.lower()}."
        )
    return order


def _move(order, target, user, reason=""):
    OrderStateChange.objects.create(order=order, previous=order.status, new=target, reason=reason, user=user)
    order.status = target
    order.save()


# ---------------------------------------------------------------- registro y edición

@transaction.atomic
def save_order(*, order, lines, user):
    """Crea o edita un pedido recibido. `lines`: dicts con flavor y quantity."""
    is_new = order.pk is None
    previous_prices = {}
    if is_new:
        if existing := Order.objects.filter(token=order.token).first():
            return existing
        order.user = user
    else:
        if not _lock(order).is_editable:
            raise DomainError("Solo se puede editar un pedido recibido.")
        previous_prices = dict(order.lines.values_list("flavor_id", "unit_price"))

    if order.mode == Order.Mode.PICKUP:
        order.delivery_fee = 0
    # Al editar se respeta el precio pactado de los sabores que ya estaban.
    prices = {ln["flavor"].pk: previous_prices.get(ln["flavor"].pk, ln["flavor"].price) for ln in lines}
    order.subtotal = sum(ln["quantity"] * prices[ln["flavor"].pk] for ln in lines)
    if order.discount > order.subtotal:
        raise DomainError("El descuento no puede superar el valor de las galletas.")
    order.total = order.subtotal - order.discount + order.delivery_fee
    if not is_new and order.total < order.paid_amount:
        raise DomainError("El nuevo total es menor que lo ya pagado. Revierte el pago primero.")
    order.save()

    order.lines.all().delete()
    OrderLine.objects.bulk_create(
        OrderLine(order=order, flavor=ln["flavor"], quantity=ln["quantity"], unit_price=prices[ln["flavor"].pk])
        for ln in lines
    )
    if is_new:
        OrderStateChange.objects.create(order=order, new=Status.RECEIVED, user=user)
    return order


@transaction.atomic
def set_packaging(order, lines):
    order = _lock(order)
    if not order.is_editable:
        raise DomainError("El empaque se define antes de confirmar el pedido.")
    order.packaging.all().delete()
    OrderPackaging.objects.bulk_create(
        OrderPackaging(order=order, item=ln["item"], quantity=ln["quantity"]) for ln in lines
    )


# ---------------------------------------------------------------- necesidades

def build_plan(order):
    """Calcula qué necesita el pedido sin modificar nada.

    Primero usa galletas listas; solo para las que faltan pide ingredientes. Así nunca se
    reservan a la vez una galleta terminada y sus materias primas.
    """
    needs = defaultdict(Decimal)
    lines, problems = [], []
    for line in order.lines.select_related("flavor__item__balance"):
        finished = line.flavor.item
        recipe = recipes.current_recipe(finished)
        from_stock = min(line.quantity, int(finished.balance.available))
        to_produce = line.quantity - from_stock
        if from_stock:
            needs[finished, Kind.FINISHED] += from_stock
        if recipe:
            if to_produce:
                for item, amount in recipes.requirements(recipe, to_produce, packaging=False).items():
                    needs[item, Kind.COMPONENT] += amount
            for item, amount in recipes.requirements(recipe, line.quantity, packaging=True).items():
                needs[item, Kind.PACKAGING] += amount
        elif to_produce:
            problems.append(f"{line.flavor.name} no tiene receta y solo hay {from_stock} listas.")
        lines.append({"line": line, "recipe": recipe, "from_stock": from_stock})
    for pack in order.packaging.select_related("item__balance"):
        needs[pack.item, Kind.PACKAGING] += pack.quantity
    return {"needs": dict(needs), "lines": lines, "problems": problems}


def total_by_item(needs):
    totals = defaultdict(Decimal)
    for (item, _), amount in needs.items():
        totals[item] += amount
    return dict(totals)


# ---------------------------------------------------------------- transiciones

@transaction.atomic
def confirm(order, user):
    """Congela recetas y reserva todo lo necesario, o no reserva nada."""
    order = _lock(order, Status.CONFIRMED)
    if order.terms == Order.Terms.PREPAID and order.due > 0:
        raise DomainError("Este pedido es de pago anticipado: registra el pago completo antes de confirmar.")
    # Se bloquean los saldos y se recalcula, por si otro pedido tomó existencias entretanto.
    stock.lock_balances([item.pk for item, _ in build_plan(order)["needs"]])
    plan = build_plan(order)
    if plan["problems"]:
        raise DomainError(" ".join(plan["problems"]))
    stock.reserve(total_by_item(plan["needs"]))
    OrderRequirement.objects.bulk_create(
        OrderRequirement(order=order, item=item, kind=kind, quantity=amount)
        for (item, kind), amount in plan["needs"].items()
    )
    for row in plan["lines"]:
        line = row["line"]
        line.recipe, line.from_stock = row["recipe"], row["from_stock"]
        line.is_produced = line.to_produce == 0
        line.save()
    _move(order, Status.CONFIRMED, user)
    return order


@transaction.atomic
def start(order, user):
    order = _lock(order, Status.PREPARING)
    _move(order, Status.PREPARING, user)
    return order


@transaction.atomic
def produce(order, user):
    """Registra el horneado: consume los ingredientes reservados y reserva las galletas obtenidas."""
    order = _lock(order)
    if order.status != Status.PREPARING:
        raise DomainError("El pedido debe estar en preparación para registrar el horneado.")
    for line in order.lines.filter(is_produced=False).select_related("recipe", "flavor__item"):
        quantity = Decimal(line.to_produce)
        run = run_production(
            recipe=line.recipe, planned_quantity=quantity, actual_quantity=quantity, user=user, order=order,
            token=uuid.uuid5(order.token, f"line-{line.pk}"), from_reserved=True,
        )
        for used in run.inputs.all():
            _consume(order, used.item, Kind.COMPONENT, used.quantity)
        finished = line.flavor.item
        stock.reserve({finished: quantity})
        requirement, created = OrderRequirement.objects.get_or_create(
            order=order, item=finished, kind=Kind.FINISHED, defaults={"quantity": quantity}
        )
        if not created:
            requirement.quantity += quantity
            requirement.save()
        line.is_produced = True
        line.save()
    return order


def _consume(order, item, kind, quantity):
    requirement = OrderRequirement.objects.get(order=order, item=item, kind=kind)
    requirement.consumed += quantity
    requirement.save()


@transaction.atomic
def dispatch(order, user):
    """Descuenta galletas y empaques reservados. Es el único momento en que salen del inventario."""
    order = _lock(order, Status.DISPATCHED)
    if order.lines.filter(is_produced=False).exists():
        raise DomainError("Registra el horneado antes de despachar.")
    requirements = [r for r in order.requirements.select_related("item").order_by("item_id") if r.active > 0]
    stock.lock_balances([r.item_id for r in requirements])
    for requirement in requirements:
        amount = requirement.active
        stock.record_movement(
            item=requirement.item, quantity=-amount, kind=StockMovement.Kind.ORDER, user=user,
            key=f"order:{order.pk}:dispatch:{requirement.pk}", reason=order.code,
            source_type="order", source_id=order.pk, from_reserved=amount,
        )
        requirement.consumed += amount
        requirement.save()
    _move(order, Status.DISPATCHED, user)
    return order


@transaction.atomic
def finish(order, user):
    """Entrega confirmada: reconoce la venta y no vuelve a tocar el inventario."""
    order = _lock(order, Status.FINISHED)
    order.finished_at = timezone.now()
    _move(order, Status.FINISHED, user)
    return order


@transaction.atomic
def cancel(order, user, reason):
    order = _lock(order, Status.CANCELLED)
    if not reason:
        raise DomainError("Escribe el motivo de la cancelación.")
    for requirement in order.requirements.select_related("item").order_by("item_id"):
        if requirement.active > 0:
            stock.release(requirement.item, requirement.active)
            requirement.released += requirement.active
            requirement.save()
    _move(order, Status.CANCELLED, user, reason)
    return order


# ---------------------------------------------------------------- pagos y costo

@transaction.atomic
def add_payment(*, order, user, token, **data):
    order = _lock(order)
    if existing := Payment.objects.filter(token=token).first():
        return existing
    if order.status == Status.CANCELLED:
        raise DomainError("El pedido está cancelado.")
    if data["amount"] > order.due:
        raise DomainError("El pago supera el saldo pendiente.")
    return Payment.objects.create(order=order, user=user, token=token, **data)


def order_cost(order):
    """Costo real de lo despachado. None si algún artículo salió sin costo conocido."""
    movements = StockMovement.objects.filter(source_type="order", source_id=order.pk)
    costs = [m.total_cost for m in movements]
    return None if not costs or None in costs else sum(costs)


