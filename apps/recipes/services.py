from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction
from django.db.models import Max

from apps.core.exceptions import DomainError
from apps.inventory.models import Item
from apps.inventory.services import quantize

from .models import RecipeLine, RecipeVersion

PACKAGING = RecipeLine.Role.PACKAGING


def current_recipe(item):
    return RecipeVersion.objects.filter(output=item, is_current=True).first()


@transaction.atomic
def save_new_version(*, output, yield_quantity, lines, user, notes=""):
    """`lines`: dicts con item, quantity y role. La versión anterior deja de estar vigente."""
    Item.objects.select_for_update().get(pk=output.pk)
    if not lines:
        raise DomainError("La receta necesita al menos un componente.")
    if yield_quantity <= 0 or any(line["quantity"] <= 0 for line in lines):
        raise DomainError("Las cantidades y el rendimiento deben ser mayores que cero.")
    _reject_cycles(output, [line["item"] for line in lines])

    versions = RecipeVersion.objects.filter(output=output)
    number = (versions.aggregate(last=Max("number"))["last"] or 0) + 1
    versions.filter(is_current=True).update(is_current=False)
    version = RecipeVersion.objects.create(
        output=output, number=number, yield_quantity=yield_quantity, notes=notes, created_by=user
    )
    RecipeLine.objects.bulk_create(
        RecipeLine(recipe=version, item=ln["item"], quantity=ln["quantity"], role=ln["role"]) for ln in lines
    )
    return version


def _reject_cycles(output, components):
    """Impide que una preparación termine necesitándose a sí misma."""
    graph = defaultdict(set)
    edges = RecipeLine.objects.filter(recipe__is_current=True).values_list("recipe__output_id", "item_id")
    for parent, child in edges:
        graph[parent].add(child)
    pending, seen = [item.pk for item in components], set()
    while pending:
        node = pending.pop()
        if node == output.pk:
            raise DomainError(f"La receta es circular: “{output.name}” terminaría necesitándose a sí misma.")
        if node not in seen:
            seen.add(node)
            pending.extend(graph[node])


def requirements(recipe, quantity, *, packaging):
    """Componentes para producir `quantity`. `packaging` elige empaque individual o fórmula."""
    needs = defaultdict(Decimal)
    for line in recipe.lines.select_related("item__balance"):
        if (line.role == PACKAGING) == packaging:
            needs[line.item] += quantize(line.quantity * quantity / recipe.yield_quantity)
    return {item: amount for item, amount in needs.items() if amount > 0}


@dataclass
class Costing:
    """Costo teórico por unidad producida. `total` es None si falta algún costo."""

    lines: list
    total: Decimal | None
    missing: list


def item_cost(item):
    """Costo real, si no el de referencia, si no el que resulte de su propia receta."""
    if item.current_cost is not None:
        return item.current_cost
    recipe = current_recipe(item)
    return cost_recipe(recipe).total if recipe else None


def cost_recipe(recipe):
    lines, missing, total = [], [], Decimal("0")
    for line in recipe.lines.select_related("item__balance"):
        unit_cost = item_cost(line.item)
        cost = None if unit_cost is None else line.quantity * unit_cost / recipe.yield_quantity
        if cost is None:
            missing.append(line.item)
        else:
            total += cost
        lines.append({"line": line, "unit_cost": unit_cost, "cost": cost})
    return Costing(lines, None if missing else total, missing)


def flavor_economics(flavor):
    recipe = current_recipe(flavor.item)
    costing = cost_recipe(recipe) if recipe else None
    cost = costing.total if costing else None
    profit = None if cost is None else flavor.price - cost
    return {
        "flavor": flavor, "recipe": recipe, "costing": costing, "cost": cost, "profit": profit,
        "margin": None if profit is None else profit / flavor.price * 100,
    }
