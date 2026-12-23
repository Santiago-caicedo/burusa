import uuid

from django.db import models
from django.urls import reverse
from django.utils import timezone

from apps.inventory.models import QTY, UNIT_COST, Item
from apps.recipes.models import RecipeVersion


class ProductionRun(models.Model):
    """Producción o transformación ya realizada: consume insumos y genera un artículo."""

    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    recipe = models.ForeignKey(RecipeVersion, on_delete=models.PROTECT, related_name="runs")
    order = models.ForeignKey(
        "orders.Order", on_delete=models.PROTECT, null=True, blank=True, related_name="production_runs"
    )
    planned_quantity = models.DecimalField("cantidad planeada", **QTY)
    actual_quantity = models.DecimalField("cantidad obtenida", **QTY)
    unit_cost = models.DecimalField("costo unitario", null=True, **UNIT_COST)
    notes = models.CharField("motivo de merma o notas", max_length=200, blank=True)
    produced_at = models.DateTimeField("fecha", default=timezone.now)
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True)

    class Meta:
        verbose_name = "producción"
        verbose_name_plural = "producciones"
        ordering = ["-produced_at", "-id"]

    def __str__(self):
        return f"{self.code} · {self.recipe.output.name}"

    def get_absolute_url(self):
        return reverse("production:detail", args=[self.pk])

    @property
    def code(self):
        return f"PRD-{self.pk:04d}"

    @property
    def difference(self):
        return self.actual_quantity - self.planned_quantity


class ProductionInput(models.Model):
    run = models.ForeignKey(ProductionRun, on_delete=models.CASCADE, related_name="inputs")
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    planned = models.DecimalField("según receta", **QTY)
    quantity = models.DecimalField("consumo real", **QTY)
    unit_cost = models.DecimalField("costo unitario", null=True, **UNIT_COST)

    @property
    def total_cost(self):
        return None if self.unit_cost is None else self.quantity * self.unit_cost
