from decimal import Decimal

from django.test import TestCase

from apps.accounts.models import User
from apps.inventory.models import Item, StockBalance, StockMovement
from apps.inventory.services import record_movement


class BurusaTestCase(TestCase):
    """Datos sintéticos; nunca clientes ni recetas reales."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("admin_test", password="clave-de-prueba", role=User.Role.ADMIN)

    def item(self, name, unit="g", kind=Item.Kind.RAW, stock=0, cost=None):
        item = Item.objects.create(sku=name.upper(), name=name, unit=unit, kind=kind)
        if stock:
            record_movement(
                item=item, quantity=stock, kind=StockMovement.Kind.OPENING, key=f"open:{name}",
                user=self.user, unit_cost=cost,
            )
        return item

    def balance(self, item):
        return StockBalance.objects.get(item=item)

    def assertStock(self, item, on_hand, reserved=0):
        balance = self.balance(item)
        self.assertEqual((balance.on_hand, balance.reserved), (Decimal(on_hand), Decimal(reserved)), item.name)
