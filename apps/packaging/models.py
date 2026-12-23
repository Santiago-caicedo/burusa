from django.core.exceptions import ValidationError
from django.db import models

from apps.inventory.models import POSITIVE, QTY, Item


class PackagingRule(models.Model):
    """Regla editable para sugerir el empaque de un pedido."""

    class Scope(models.TextChoices):
        BOX = "CAJA", "Es una caja"
        PER_BOX = "POR_CAJA", "Se usa por cada caja"
        PER_COOKIE = "POR_GALLETA", "Se usa por cada galleta"
        PER_ORDER = "POR_PEDIDO", "Se usa por cada pedido"

    item = models.ForeignKey(Item, on_delete=models.PROTECT, verbose_name="artículo de empaque")
    scope = models.CharField("alcance", max_length=12, choices=Scope.choices)
    capacity = models.PositiveIntegerField(
        "capacidad", null=True, blank=True, help_text="Galletas que caben. Solo para cajas."
    )
    quantity = models.DecimalField("cantidad", default=1, validators=POSITIVE, **QTY)
    is_active = models.BooleanField("activa", default=True)
    notes = models.CharField("notas", max_length=200, blank=True)

    class Meta:
        verbose_name = "regla de empaque"
        verbose_name_plural = "reglas de empaque"
        ordering = ["scope", "capacity"]

    def __str__(self):
        return f"{self.item.name} · {self.get_scope_display()}"

    def clean(self):
        if self.scope == self.Scope.BOX and not self.capacity:
            raise ValidationError({"capacity": "Indica cuántas galletas caben en la caja."})
        if self.scope != self.Scope.BOX:
            self.capacity = None
