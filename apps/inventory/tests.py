from decimal import Decimal

from apps.core.exceptions import DomainError, ShortageError
from apps.core.testing import BurusaTestCase
from apps.inventory import services
from apps.inventory.models import StockMovement

Kind = StockMovement.Kind


class LedgerTests(BurusaTestCase):
    def move(self, item, quantity, key, kind=Kind.ADJUSTMENT, **extra):
        return services.record_movement(item=item, quantity=quantity, kind=kind, key=key, user=self.user, **extra)

    def test_opening_purchase_and_use(self):
        item = self.item("queso", unit="und", stock=4)
        self.move(item, 4, "compra", Kind.PURCHASE)
        self.move(item, -3, "uso", Kind.USE)
        self.assertStock(item, 5)
        self.assertEqual(services.reconcile(), [])

    def test_stock_never_goes_negative(self):
        item = self.item("harina", stock=100)
        with self.assertRaises(ShortageError):
            self.move(item, -101, "salida")
        self.assertStock(item, 100)

    def test_same_key_does_not_duplicate_and_different_payload_conflicts(self):
        item = self.item("harina", stock=100)
        first = self.move(item, -10, "doble-clic")
        self.assertEqual(self.move(item, -10, "doble-clic"), first)
        self.assertStock(item, 90)
        with self.assertRaises(DomainError):
            self.move(item, -20, "doble-clic")

    def test_weighted_average_cost_and_frozen_outflow(self):
        item = self.item("masa", stock=1000, cost=10)
        self.move(item, 1000, "compra-2", Kind.PURCHASE, unit_cost=14)
        self.assertEqual(self.balance(item).avg_cost, Decimal("12"))
        out = self.move(item, -100, "salida")
        self.assertEqual(out.total_cost, Decimal("1200"))
        self.move(item, 1000, "compra-3", Kind.PURCHASE, unit_cost=20)
        out.refresh_from_db()
        self.assertEqual(out.unit_cost, Decimal("12"))

    def test_unknown_cost_is_not_zero(self):
        item = self.item("sin-costo", stock=10)
        self.assertIsNone(self.balance(item).avg_cost)
        self.assertIsNone(self.move(item, -1, "salida").total_cost)

    def test_reversal_is_linked_and_only_once(self):
        item = self.item("harina", stock=100, cost=5)
        waste = self.move(item, -30, "merma", Kind.WASTE)
        services.reverse_movement(waste, user=self.user, reason="error")
        self.assertStock(item, 100)
        waste.refresh_from_db()
        with self.assertRaises(DomainError):
            services.reverse_movement(waste, user=self.user, reason="otra vez")

    def test_movements_are_immutable(self):
        movement = self.item("harina", stock=1).movements.get()
        with self.assertRaises(TypeError):
            movement.save()
        with self.assertRaises(TypeError):
            movement.delete()

    def test_reservation_reduces_available_not_on_hand(self):
        item = self.item("masa", stock=5000)
        services.reserve({item: Decimal("1500")})
        self.assertStock(item, 5000, 1500)
        self.assertEqual(self.balance(item).available, Decimal("3500"))
        with self.assertRaises(ShortageError):
            self.move(item, -3600, "salida")
        services.release(item, Decimal("1500"))
        self.assertStock(item, 5000)

    def test_reservation_is_all_or_nothing(self):
        a, b = self.item("a", stock=10), self.item("b", stock=1)
        with self.assertRaises(ShortageError):
            services.reserve({a: Decimal("5"), b: Decimal("2")})
        self.assertStock(a, 10)
