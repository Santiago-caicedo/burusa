from collections import defaultdict
from decimal import Decimal

from .models import PackagingRule


def suggest(cookies):
    """Plan sugerido {artículo: cantidad} y aviso.

    Solo propone caja cuando la capacidad coincide exactamente. Cómo combinar cajas es una
    decisión pendiente del negocio, así que en los demás casos la elige el operador.
    """
    Scope = PackagingRule.Scope
    rules = list(PackagingRule.objects.filter(is_active=True).select_related("item"))
    plan, warning = defaultdict(Decimal), ""
    box = next((r for r in rules if r.scope == Scope.BOX and r.capacity == cookies), None)
    if box:
        plan[box.item] += box.quantity
    if not rules:
        warning = "Aún no hay reglas de empaque. Agrega el empaque a mano o crea las reglas en Empaques."
    elif not box:
        warning = f"No hay una caja para exactamente {cookies} galletas. Elige las cajas y sus stickers."
    multiplier = {Scope.PER_BOX: 1 if box else 0, Scope.PER_COOKIE: cookies, Scope.PER_ORDER: 1}
    for rule in rules:
        amount = rule.quantity * multiplier.get(rule.scope, 0)
        if amount:
            plan[rule.item] += amount
    return dict(plan), warning
