from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse

from apps.core.models import TimeStampedModel
from apps.inventory.models import POSITIVE, QTY, Item


class Flavor(TimeStampedModel):
    """Sabor que se vende. Su existencia física es el artículo terminado `item`."""

    item = models.OneToOneField(Item, on_delete=models.PROTECT, related_name="flavor", editable=False)
    name = models.CharField("nombre", max_length=80, unique=True)
    description = models.TextField("descripción", blank=True)
    price = models.PositiveIntegerField("precio de venta (COP)", validators=[MinValueValidator(1)])
    photo = models.ImageField("foto", upload_to="flavors/", blank=True)
    is_active = models.BooleanField("a la venta", default=True)

    class Meta:
        verbose_name = "sabor"
        verbose_name_plural = "sabores"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("recipes:detail", args=[self.item_id])


class RecipeVersion(models.Model):
    """Receta de una galleta o de una preparación (masa, ganache, bolsa lista...).

    Editar una receta crea una versión nueva; las anteriores quedan congeladas.
    """

    output = models.ForeignKey(
        Item, on_delete=models.PROTECT, related_name="recipe_versions", verbose_name="produce"
    )
    number = models.PositiveIntegerField("versión")
    yield_quantity = models.DecimalField("rendimiento", validators=POSITIVE, **QTY)
    is_current = models.BooleanField("vigente", default=True)
    notes = models.CharField("notas", max_length=250, blank=True)
    created_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True)
    created_at = models.DateTimeField("creada", auto_now_add=True)

    class Meta:
        verbose_name = "versión de receta"
        verbose_name_plural = "versiones de receta"
        ordering = ["output__name", "-number"]
        constraints = [
            models.UniqueConstraint(fields=["output", "number"], name="unique_recipe_number"),
            models.UniqueConstraint(
                fields=["output"], condition=Q(is_current=True), name="one_current_recipe"
            ),
        ]

    def __str__(self):
        return f"{self.output.name} v{self.number}"


class RecipeLine(models.Model):
    class Role(models.TextChoices):
        INGREDIENT = "INGREDIENTE", "Ingrediente"
        COMPLEMENT = "COMPLEMENTO", "Complemento"
        PACKAGING = "EMPAQUE_INDIVIDUAL", "Empaque individual"

    recipe = models.ForeignKey(RecipeVersion, on_delete=models.CASCADE, related_name="lines")
    item = models.ForeignKey(Item, on_delete=models.PROTECT, related_name="used_in", verbose_name="artículo")
    quantity = models.DecimalField("cantidad", validators=POSITIVE, **QTY)
    role = models.CharField("rol", max_length=20, choices=Role.choices, default=Role.INGREDIENT)

    class Meta:
        verbose_name = "línea de receta"
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["recipe", "item"], name="unique_recipe_item")]

    def __str__(self):
        return f"{self.item.name}: {self.quantity}"
