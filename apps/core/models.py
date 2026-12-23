from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField("creado", auto_now_add=True)
    updated_at = models.DateTimeField("actualizado", auto_now=True)

    class Meta:
        abstract = True


class PaymentMethod(models.TextChoices):
    CASH = "efectivo", "Efectivo"
    NEQUI = "nequi", "Nequi"
    BANCOLOMBIA = "bancolombia", "Bancolombia"
    DAVIPLATA = "daviplata", "Daviplata"
