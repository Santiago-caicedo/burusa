from decimal import Decimal

from django.db import transaction

from apps.core.exceptions import DomainError, ShortageError
from apps.inventory import services as stock
from apps.inventory.models import Item, StockMovement
from apps.recipes import services as recipes

from .models import ProductionInput, ProductionRun


def planned_inputs(recipe, quantity):
    """Insumos según receta.

    En galletas se excluye el empaque individual: se consume al despachar, no al hornear.
    En preparaciones y bolsas listas todo lo de la receta se consume al fabricar.
    """
    needs = recipes.requirements(recipe, quantity, packaging=False)
    if recipe.output.kind != Item.Kind.FINISHED:
        for item, amount in recipes.requirements(recipe, quantity, packaging=True).items():
            needs[item] = needs.get(item, Decimal("0")) + amount
    return needs


@transaction.atomic
def run_production(
    *, recipe, planned_quantity, actual_quantity, user, token, inputs=None, notes="", order=None, from_reserved=False
):
    """Consume insumos y da entrada al producto en una sola transacción.

    `inputs` son los consumos reales {item: cantidad}; si se omite, los de la receta.
    El costo total de los insumos se reparte sobre la cantidad realmente obtenida.
    """
    existing = ProductionRun.objects.filter(token=token).first()
    if existing:
        return existing
    if actual_quantity <= 0:
        raise DomainError("La cantidad obtenida debe ser mayor que cero.")

    planned = planned_inputs(recipe, planned_quantity)
    used = {i: q for i, q in (planned if inputs is None else inputs).items() if q > 0}
    if not used:
        raise DomainError("La producción debe consumir al menos un insumo.")
    if actual_quantity < planned_quantity and not notes:
        raise DomainError("Se obtuvo menos de lo planeado: escribe el motivo de la merma.")

    stock.lock_balances([item.pk for item in used] + [recipe.output_id])
    if not from_reserved and (shortages := stock.find_shortages(used)):
        raise ShortageError(shortages)

    run = ProductionRun.objects.create(
        token=token, recipe=recipe, order=order, planned_quantity=planned_quantity,
        actual_quantity=actual_quantity, notes=notes, user=user,
    )
    common = {"user": user, "source_type": "production", "source_id": run.pk, "reason": run.code}
    total = Decimal("0")
    for item, quantity in used.items():
        movement = stock.record_movement(
            item=item, quantity=-quantity, kind=StockMovement.Kind.PRODUCTION_OUT,
            key=f"production:{run.pk}:in:{item.pk}",
            from_reserved=quantity if from_reserved else Decimal("0"), **common,
        )
        ProductionInput.objects.create(
            run=run, item=item, planned=planned.get(item, 0), quantity=quantity, unit_cost=movement.unit_cost
        )
        total = None if total is None or movement.unit_cost is None else total + movement.total_cost

    if total is not None:
        run.unit_cost = (total / actual_quantity).quantize(stock.COST_STEP)
        run.save(update_fields=["unit_cost"])
    stock.record_movement(
        item=recipe.output, quantity=actual_quantity, kind=StockMovement.Kind.PRODUCTION_IN,
        key=f"production:{run.pk}:out", unit_cost=run.unit_cost, **common,
    )
    return run
