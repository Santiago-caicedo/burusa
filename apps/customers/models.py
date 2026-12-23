from django.db import models
from django.urls import reverse

from apps.core.models import TimeStampedModel


class Customer(TimeStampedModel):
    name = models.CharField("nombre completo", max_length=120)
    phone = models.CharField("teléfono", max_length=30, blank=True)
    address = models.CharField("dirección", max_length=200, blank=True)
    notes = models.TextField("notas", blank=True)

    class Meta:
        verbose_name = "cliente"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} · {self.phone}" if self.phone else self.name

    def get_absolute_url(self):
        return reverse("customers:detail", args=[self.pk])
