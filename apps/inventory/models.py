from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.urls import reverse
from django.utils import timezone

from apps.core.models import TimeStampedModel

QTY = {"max_digits": 14, "decimal_places": 3}
UNIT_COST = {"max_digits": 16, "decimal_places": 6}
POSITIVE = [MinValueValidator(Decimal("0.001"))]
NOT_NEGATIVE = [MinValueValidator(Decimal("0"))]


class Category(models.Model):
    name = models.CharField("nombre", max_length=80, unique=True)

    class Meta:
        verbose_name = "categoría"
        ordering = ["name"]

    def __str__(self):
        return self.name


class ItemQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True)

    def low_stock(self):
        """Disponible por debajo del mínimo definido."""
        return self.active().filter(
            min_stock__gt=0, balance__on_hand__lt=F("min_stock") + F("balance__reserved")
        )


class Item(TimeStampedModel):
    class Kind(models.TextChoices):
        RAW = "MATERIA_PRIMA", "Materia prima"
        PREPARATION = "PREPARACION", "Preparación"
        COMPLEMENT = "COMPLEMENTO", "Complemento"
        PACK_RAW = "EMPAQUE_BRUTO", "Empaque sin preparar"
        PACK_READY = "EMPAQUE_PREPARADO", "Empaque preparado"
        SUPPLY = "ASEO", "Aseo y dotación"
        FINISHED = "TERMINADO", "Galleta terminada"

    class Unit(models.TextChoices):
        GRAM = "g", "Gramos (g)"
        MILLILITER = "ml", "Mililitros (ml)"
        UNIT = "und", "Unidades (und)"

    sku = models.CharField("SKU", max_length=40, unique=True)
    name = models.CharField("nombre", max_length=120)
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, null=True, blank=True, verbose_name="categoría"
    )
    kind = models.CharField("tipo", max_length=20, choices=Kind.choices, default=Kind.RAW)
    unit = models.CharField("unidad base", max_length=3, choices=Unit.choices, default=Unit.GRAM)
    min_stock = models.DecimalField("stock mínimo", default=0, validators=NOT_NEGATIVE, **QTY)
    reference_cost = models.DecimalField(
        "costo de referencia",
        null=True,
        blank=True,
        validators=NOT_NEGATIVE,
        help_text="Por unidad base. Se usa para estimar mientras no haya compras registradas.",
        **UNIT_COST,
    )
    is_active = models.BooleanField("activo", default=True)
    notes = models.TextField("notas", blank=True)

    objects = ItemQuerySet.as_manager()

    class Meta:
        verbose_name = "artículo"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.unit})"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        StockBalance.objects.get_or_create(item=self)

    def get_absolute_url(self):
        return reverse("inventory:detail", args=[self.pk])

    @property
    def current_cost(self):
        """Costo promedio real; si aún no existe, el de referencia; None si no se conoce."""
        average = self.balance.avg_cost
        return average if average is not None else self.reference_cost

    @property
    def is_low(self):
        return self.min_stock > 0 and self.balance.available < self.min_stock


class PurchaseUnit(models.Model):
    """Presentación de compra: cuánto trae en la unidad base del artículo."""

    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="purchase_units")
    name = models.CharField("presentación", max_length=80)
    factor = models.DecimalField("contenido en unidad base", validators=POSITIVE, **QTY)

    class Meta:
        verbose_name = "presentación"
        verbose_name_plural = "presentaciones"
        ordering = ["item__name", "factor"]
        constraints = [models.UniqueConstraint(fields=["item", "name"], name="unique_presentation")]

    def __str__(self):
        return f"{self.item.name} · {self.name}"


class StockBalance(models.Model):
    """Saldo materializado. Solo lo modifica apps.inventory.services."""

    item = models.OneToOneField(Item, on_delete=models.CASCADE, related_name="balance", primary_key=True)
    on_hand = models.DecimalField("físico", default=0, **QTY)
    reserved = models.DecimalField("reservado", default=0, **QTY)
    avg_cost = models.DecimalField("costo promedio", null=True, blank=True, **UNIT_COST)

    class Meta:
        verbose_name = "saldo"
        constraints = [
            models.CheckConstraint(condition=Q(on_hand__gte=0), name="stock_not_negative"),
            models.CheckConstraint(
                condition=Q(reserved__gte=0) & Q(reserved__lte=F("on_hand")), name="reserved_within_stock"
            ),
        ]

    @property
    def available(self):
        return self.on_hand - self.reserved

    @property
    def value(self):
        return None if self.avg_cost is None else self.on_hand * self.avg_cost


class StockMovement(models.Model):
    """Evento inmutable. Los errores se corrigen con un reverso, nunca editando."""

    class Kind(models.TextChoices):
        OPENING = "APERTURA", "Inventario inicial"
        PURCHASE = "COMPRA", "Compra"
        PRODUCTION_IN = "PRODUCCION_ENTRADA", "Entrada por producción"
        PRODUCTION_OUT = "PRODUCCION_SALIDA", "Consumo en producción"
        ORDER = "PEDIDO", "Despacho de pedido"
        WASTE = "MERMA", "Merma o daño"
        USE = "USO", "Uso interno u obsequio"
        ADJUSTMENT = "AJUSTE", "Ajuste por conteo"
        REVERSAL = "REVERSO", "Reverso"

    MANUAL = (Kind.OPENING, Kind.WASTE, Kind.USE, Kind.ADJUSTMENT)

    event_key = models.CharField(max_length=120, unique=True, editable=False)
    item = models.ForeignKey(Item, on_delete=models.PROTECT, related_name="movements")
    kind = models.CharField("tipo", max_length=20, choices=Kind.choices)
    quantity = models.DecimalField("cantidad", **QTY)
    unit_cost = models.DecimalField("costo unitario", null=True, blank=True, **UNIT_COST)
    balance_after = models.DecimalField("saldo", **QTY)
    reason = models.CharField("motivo", max_length=200, blank=True)
    source_type = models.CharField(max_length=20, blank=True)
    source_id = models.BigIntegerField(null=True, blank=True)
    reverses = models.OneToOneField(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="reversed_by"
    )
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True)
    occurred_at = models.DateTimeField("fecha", default=timezone.now)

    class Meta:
        verbose_name = "movimiento"
        ordering = ["-occurred_at", "-id"]
        indexes = [models.Index(fields=["source_type", "source_id"])]
        constraints = [models.CheckConstraint(condition=~Q(quantity=0), name="movement_not_zero")]

    def __str__(self):
        return f"{self.get_kind_display()} · {self.item.name} · {self.quantity}"

    def save(self, *args, **kwargs):
        if self.pk:
            raise TypeError("Los movimientos de inventario no se editan; registra un reverso.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("Los movimientos de inventario no se borran; registra un reverso.")

    @property
    def total_cost(self):
        return None if self.unit_cost is None else abs(self.quantity) * self.unit_cost

    @property
    def can_reverse(self):
        return self.kind in self.MANUAL and not hasattr(self, "reversed_by")
