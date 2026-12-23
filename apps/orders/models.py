import uuid

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q, Sum
from django.db.models.functions import Coalesce
from django.urls import reverse
from django.utils import timezone

from apps.core.models import PaymentMethod, TimeStampedModel
from apps.customers.models import Customer
from apps.inventory.models import POSITIVE, QTY, Item
from apps.recipes.models import Flavor, RecipeVersion


class OrderQuerySet(models.QuerySet):
    def with_paid(self):
        confirmed = Sum("payments__amount", filter=Q(payments__is_reversed=False))
        return self.annotate(paid=Coalesce(confirmed, 0)).order_by("-order_date", "-id")

    def open(self):
        return self.exclude(status__in=[Order.Status.FINISHED, Order.Status.CANCELLED])

    def to_deliver(self):
        """Pedidos que todavía no salen."""
        return self.filter(status__in=[Order.Status.RECEIVED, Order.Status.CONFIRMED, Order.Status.PREPARING])


class Order(TimeStampedModel):
    class Status(models.TextChoices):
        RECEIVED = "RECIBIDO", "Recibido"
        CONFIRMED = "CONFIRMADO", "Confirmado"
        PREPARING = "EN_PREPARACION", "En preparación"
        DISPATCHED = "DESPACHADO", "Despachado"
        FINISHED = "FINALIZADO", "Finalizado"
        CANCELLED = "CANCELADO", "Cancelado"

    class Channel(models.TextChoices):
        WHATSAPP = "whatsapp", "WhatsApp"
        INSTAGRAM = "instagram", "Instagram"
        PERSON = "presencial", "Presencial"
        OTHER = "otro", "Otro"

    class Mode(models.TextChoices):
        DELIVERY = "domicilio", "Domicilio"
        PICKUP = "recogida", "Recogida"

    class Terms(models.TextChoices):
        PREPAID = "anticipado", "Pago antes de preparar"
        ON_DELIVERY = "contraentrega", "Pago contra entrega"

    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    customer = models.ForeignKey(
        Customer, on_delete=models.PROTECT, related_name="orders", verbose_name="cliente"
    )
    channel = models.CharField("canal", max_length=12, choices=Channel.choices, default=Channel.WHATSAPP)
    order_date = models.DateField("fecha del pedido", default=timezone.localdate)
    delivery_date = models.DateField("fecha de entrega", default=timezone.localdate)
    delivery_time = models.TimeField("hora de entrega", null=True, blank=True)
    mode = models.CharField("modalidad", max_length=10, choices=Mode.choices, default=Mode.DELIVERY)
    address = models.CharField("dirección de entrega", max_length=200, blank=True)
    terms = models.CharField("forma de cobro", max_length=14, choices=Terms.choices, default=Terms.ON_DELIVERY)
    notes = models.CharField("notas", max_length=300, blank=True)
    status = models.CharField(
        "estado", max_length=15, choices=Status.choices, default=Status.RECEIVED, editable=False
    )
    subtotal = models.PositiveIntegerField(default=0, editable=False)
    discount = models.PositiveIntegerField("descuento", default=0)
    delivery_fee = models.PositiveIntegerField("domicilio cobrado", default=0)
    total = models.PositiveIntegerField(default=0, editable=False)
    finished_at = models.DateTimeField(null=True, editable=False)
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True, editable=False)

    objects = OrderQuerySet.as_manager()

    class Meta:
        verbose_name = "pedido"
        ordering = ["-order_date", "-id"]
        indexes = [models.Index(fields=["status", "delivery_date"])]

    def __str__(self):
        return self.code

    def get_absolute_url(self):
        return reverse("orders:detail", args=[self.pk])

    @property
    def code(self):
        return f"ORD-{self.pk:04d}"

    @property
    def net_sales(self):
        """Venta de galletas, sin domicilio."""
        return self.subtotal - self.discount

    @property
    def paid_amount(self):
        if hasattr(self, "paid"):
            return self.paid
        return self.payments.filter(is_reversed=False).aggregate(s=Sum("amount"))["s"] or 0

    @property
    def due(self):
        return self.total - self.paid_amount

    @property
    def payment_status(self):
        paid = self.paid_amount
        if paid >= self.total:
            return "Pagado"
        return "Abono parcial" if paid else "Por cobrar"

    @property
    def is_pending(self):
        return self.status in (self.Status.RECEIVED, self.Status.CONFIRMED, self.Status.PREPARING)

    @property
    def is_late(self):
        return self.is_pending and self.delivery_date < timezone.localdate()

    @property
    def is_due_today(self):
        return self.is_pending and self.delivery_date == timezone.localdate()

    @property
    def is_editable(self):
        return self.status == self.Status.RECEIVED

    @property
    def cookie_count(self):
        return sum(line.quantity for line in self.lines.all())


class OrderLine(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="lines")
    flavor = models.ForeignKey(Flavor, on_delete=models.PROTECT, related_name="order_lines", verbose_name="sabor")
    quantity = models.PositiveIntegerField("cantidad", default=1, validators=[MinValueValidator(1)])
    unit_price = models.PositiveIntegerField("precio unitario", editable=False)
    # Se congelan al confirmar:
    recipe = models.ForeignKey(RecipeVersion, on_delete=models.PROTECT, null=True, editable=False)
    from_stock = models.PositiveIntegerField("tomadas de existencias", default=0, editable=False)
    is_produced = models.BooleanField(default=False, editable=False)

    class Meta:
        verbose_name = "línea de pedido"
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["order", "flavor"], name="unique_order_flavor")]

    @property
    def subtotal(self):
        return self.quantity * (self.unit_price or 0)

    @property
    def to_produce(self):
        return self.quantity - self.from_stock


class OrderPackaging(models.Model):
    """Empaque elegido para el pedido (cajas, stickers, bolsas)."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="packaging")
    item = models.ForeignKey(Item, on_delete=models.PROTECT, verbose_name="empaque")
    quantity = models.DecimalField("cantidad", validators=POSITIVE, default=1, **QTY)

    class Meta:
        verbose_name = "empaque del pedido"
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["order", "item"], name="unique_order_packaging")]


class OrderRequirement(models.Model):
    """Reserva de inventario de un pedido. Activo = cantidad − consumido − liberado."""

    class Kind(models.TextChoices):
        FINISHED = "TERMINADO", "Galleta lista"
        COMPONENT = "COMPONENTE", "Ingrediente"
        PACKAGING = "EMPAQUE", "Empaque"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="requirements")
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    kind = models.CharField(max_length=12, choices=Kind.choices)
    quantity = models.DecimalField(**QTY)
    consumed = models.DecimalField(default=0, **QTY)
    released = models.DecimalField(default=0, **QTY)

    class Meta:
        ordering = ["kind", "item__name"]
        constraints = [models.UniqueConstraint(fields=["order", "item", "kind"], name="unique_requirement")]

    @property
    def active(self):
        return self.quantity - self.consumed - self.released


class OrderStateChange(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="history")
    previous = models.CharField(max_length=15, choices=Order.Status.choices, blank=True)
    new = models.CharField(max_length=15, choices=Order.Status.choices)
    reason = models.CharField(max_length=200, blank=True)
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-at", "-id"]


class Payment(models.Model):
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="payments")
    date = models.DateField("fecha", default=timezone.localdate)
    method = models.CharField("medio", max_length=12, choices=PaymentMethod.choices, default=PaymentMethod.CASH)
    amount = models.PositiveIntegerField("valor", validators=[MinValueValidator(1)])
    reference = models.CharField("referencia", max_length=80, blank=True)
    is_reversed = models.BooleanField("revertido", default=False, editable=False)
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, null=True, editable=False)

    class Meta:
        verbose_name = "pago"
        ordering = ["-date", "-id"]
