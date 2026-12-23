from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from apps.core.models import PaymentMethod, TimeStampedModel


class Expense(TimeStampedModel):
    """Gasto operativo. Las compras de insumos NO van aquí: ya cuentan como costo de lo vendido."""

    class Category(models.TextChoices):
        LABOR = "mano_obra", "Mano de obra"
        UTILITIES = "servicios", "Servicios públicos"
        DELIVERY = "domicilios", "Domicilios pagados"
        MARKETING = "publicidad", "Publicidad"
        EQUIPMENT = "equipos", "Equipos y utensilios"
        OTHER = "otros", "Otros"

    date = models.DateField("fecha", default=timezone.localdate)
    concept = models.CharField("concepto", max_length=150)
    category = models.CharField("categoría", max_length=12, choices=Category.choices, default=Category.OTHER)
    amount = models.PositiveIntegerField("valor (COP)", validators=[MinValueValidator(1)])
    method = models.CharField(
        "pagado con", max_length=12, choices=PaymentMethod.choices, default=PaymentMethod.CASH
    )
    reference = models.CharField("referencia", max_length=80, blank=True)
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True, editable=False)

    class Meta:
        verbose_name = "gasto"
        ordering = ["-date", "-id"]

    def __str__(self):
        return self.concept


class CashAccount(models.Model):
    """Base inicial de cada medio de pago."""

    method = models.CharField("cuenta", max_length=12, choices=PaymentMethod.choices, unique=True)
    opening_balance = models.IntegerField("base inicial (COP)", default=0)

    class Meta:
        verbose_name = "cuenta"

    def __str__(self):
        return self.get_method_display()
