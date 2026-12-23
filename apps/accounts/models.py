from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrador"
        OPERATOR = "operator", "Operador"

    role = models.CharField("rol", max_length=10, choices=Role.choices, default=Role.OPERATOR)

    @property
    def is_admin(self):
        return self.is_superuser or self.role == self.Role.ADMIN
