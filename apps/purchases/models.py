import uuid

from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

from apps.core.models import PaymentMethod, TimeStampedModel
from apps.inventory.models import POSITIVE, QTY, Item, PurchaseUnit


class Supplier(TimeStampedModel):
    name = models.CharField("nombre", max_length=120, unique=True)
    contact = models.CharField("contacto", max_length=120, blank=True)
    notes = models.CharField("notas", max_length=200, blank=True)
    is_active = models.BooleanField("activo", default=True)

    class Meta:
        verbose_name = "proveedor"
        verbose_name_plural = "proveedores"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Purchase(TimeStampedModel):
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    date = models.DateField("fecha", default=timezone.localdate)
    supplier = models.ForeignKey(
        Supplier, on_delete=models.PROTECT, null=True, blank=True, verbose_name="proveedor", related_name="purchases"
    )
    method = models.CharField(
        "pagado con", max_length=12, choices=PaymentMethod.choices, default=PaymentMethod.CASH
    )
    document = models.CharField("factura o referencia", max_length=60, blank=True)
    notes = models.CharField("notas", max_length=200, blank=True)
    total = models.PositiveIntegerField("total", default=0, editable=False)
    is_void = models.BooleanField("anulada", default=False, editable=False)
    void_reason = models.CharField(max_length=200, blank=True, editable=False)
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True, editable=False)

    class Meta:
        verbose_name = "compra"
        ordering = ["-date", "-id"]

    def __str__(self):
        return self.code

    def get_absolute_url(self):
        return reverse("purchases:detail", args=[self.pk])

    @property
    def code(self):
        return f"CMP-{self.pk:04d}"


class PurchaseLine(models.Model):
    purchase = models.ForeignKey(Purchase, on_delete=models.CASCADE, related_name="lines")
    item = models.ForeignKey(Item, on_delete=models.PROTECT, verbose_name="artículo")
    presentation = models.ForeignKey(
        PurchaseUnit, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="presentación"
    )
    quantity = models.DecimalField("cantidad", validators=POSITIVE, **QTY)
    factor = models.DecimalField(default=1, editable=False, **QTY)
    total = models.PositiveIntegerField("valor total", validators=[MinValueValidator(1)])

    class Meta:
        verbose_name = "línea de compra"
        ordering = ["id"]

    @property
    def base_quantity(self):
        return self.quantity * self.factor

    @property
    def unit_cost(self):
        return self.total / self.base_quantity
