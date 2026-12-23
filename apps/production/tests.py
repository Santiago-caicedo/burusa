import uuid
from decimal import Decimal

from apps.core.exceptions import DomainError, ShortageError
from apps.core.testing import BurusaTestCase
from apps.inventory.models import Item
from apps.production.services import run_production
from apps.recipes.models import RecipeLine
from apps.recipes.services import cost_recipe, save_new_version

Role = RecipeLine.Role


def line(item, quantity, role=Role.INGREDIENT):
    return {"item": item, "quantity": Decimal(str(quantity)), "role": role}


class RecipeTests(BurusaTestCase):
    def test_new_version_replaces_current_and_keeps_history(self):
        masa, harina = self.item("masa", kind=Item.Kind.PREPARATION), self.item("harina")
        first = save_new_version(output=masa, yield_quantity=100, lines=[line(harina, 60)], user=self.user)
        second = save_new_version(output=masa, yield_quantity=100, lines=[line(harina, 70)], user=self.user)
        first.refresh_from_db()
        self.assertEqual((first.is_current, second.is_current, second.number), (False, True, 2))
        self.assertEqual(first.lines.get().quantity, Decimal("60"))

    def test_cycles_are_rejected(self):
        a, b = self.item("a", kind=Item.Kind.PREPARATION), self.item("b", kind=Item.Kind.PREPARATION)
        save_new_version(output=a, yield_quantity=1, lines=[line(b, 1)], user=self.user)
        with self.assertRaises(DomainError):
            save_new_version(output=b, yield_quantity=1, lines=[line(a, 1)], user=self.user)

    def test_cost_is_incomplete_when_a_component_has_no_cost(self):
        galleta = self.item("galleta", unit="und", kind=Item.Kind.FINISHED)
        masa, topping = self.item("masa", stock=100, cost=10), self.item("topping")
        recipe = save_new_version(output=galleta, yield_quantity=1, lines=[line(masa, 100), line(topping, 5)], user=self.user)
        self.assertIsNone(cost_recipe(recipe).total)


class TransformationTests(BurusaTestCase):
    def setUp(self):
        self.vacia = self.item("bolsa-vacia", unit="und", kind=Item.Kind.PACK_RAW, stock=100, cost=50)
        self.sticker = self.item("sticker", unit="und", kind=Item.Kind.PACK_RAW, stock=200, cost=20)
        self.lista = self.item("bolsa-lista", unit="und", kind=Item.Kind.PACK_READY)
        self.recipe = save_new_version(
            output=self.lista, yield_quantity=1, lines=[line(self.vacia, 1), line(self.sticker, 1)], user=self.user
        )

    def prepare(self, quantity, token=None, **extra):
        return run_production(
            recipe=self.recipe, planned_quantity=Decimal(quantity), actual_quantity=Decimal(quantity),
            user=self.user, token=token or uuid.uuid4(), **extra,
        )

    def test_preparing_50_bags(self):
        run = self.prepare(50)
        self.assertStock(self.vacia, 50)
        self.assertStock(self.sticker, 150)
        self.assertStock(self.lista, 50)
        self.assertEqual(run.unit_cost, Decimal("70"))

    def test_repeating_the_same_operation_does_nothing(self):
        token = uuid.uuid4()
        self.assertEqual(self.prepare(50, token), self.prepare(50, token))
        self.assertStock(self.lista, 50)

    def test_missing_sticker_changes_nothing(self):
        with self.assertRaises(ShortageError):
            self.prepare(50, inputs={self.vacia: Decimal("50"), self.sticker: Decimal("201")})
        self.assertStock(self.vacia, 100)
        self.assertStock(self.sticker, 200)
        self.assertStock(self.lista, 0)

    def test_cost_is_spread_over_real_yield_and_shortfall_needs_a_reason(self):
        harina = self.item("harina", stock=1000, cost=4)
        masa = self.item("masa", kind=Item.Kind.PREPARATION)
        recipe = save_new_version(output=masa, yield_quantity=1000, lines=[line(harina, 1000)], user=self.user)
        data = {"recipe": recipe, "planned_quantity": Decimal("1000"), "actual_quantity": Decimal("800"), "user": self.user}
        with self.assertRaises(DomainError):
            run_production(token=uuid.uuid4(), **data)
        run = run_production(token=uuid.uuid4(), notes="Se pegó a la olla", **data)
        self.assertEqual(run.unit_cost, Decimal("5"))
        self.assertStock(masa, 800)
