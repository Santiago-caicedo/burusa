import uuid
from datetime import date
from decimal import Decimal

from django.urls import reverse

from apps.accounts.models import User
from apps.core.exceptions import DomainError, ShortageError
from apps.core.periods import Period
from apps.core.testing import BurusaTestCase
from apps.customers.models import Customer
from apps.finance.services import period_summary
from apps.inventory.models import Item, StockMovement
from apps.inventory.services import record_movement, reconcile
from apps.orders import services
from apps.orders.models import Order
from apps.production.tests import line
from apps.recipes.models import Flavor, RecipeLine
from apps.recipes.services import save_new_version

Status = Order.Status


class OrderTestCase(BurusaTestCase):
    def setUp(self):
        self.masa = self.item("masa", kind=Item.Kind.PREPARATION, stock=1000, cost=10)
        self.oreo = self.item("oreo", unit="und", stock=12, cost=500)
        self.bolsa = self.item("bolsa-lista", unit="und", kind=Item.Kind.PACK_READY, stock=50, cost=100)
        self.caja = self.item("caja-x3", unit="und", kind=Item.Kind.PACK_RAW, stock=5, cost=1000)
        self.galleta = self.item("galleta-oreo", unit="und", kind=Item.Kind.FINISHED)
        self.flavor = Flavor.objects.create(item=self.galleta, name="Oreo de prueba", price=9000)
        save_new_version(
            output=self.galleta, yield_quantity=1, user=self.user,
            lines=[line(self.masa, 100), line(self.oreo, 1), line(self.bolsa, 1, RecipeLine.Role.PACKAGING)],
        )
        self.customer = Customer.objects.create(name="Cliente Ficticio")

    def order(self, quantity=3, box=True, **fields):
        order = services.save_order(
            order=Order(customer=self.customer, mode=Order.Mode.PICKUP, **fields),
            lines=[{"flavor": self.flavor, "quantity": quantity}], user=self.user,
        )
        if box:
            services.set_packaging(order, [{"item": self.caja, "quantity": Decimal("1")}])
        return order

    def advance(self, order, *steps):
        for step in steps:
            step(order, self.user)
        order.refresh_from_db()
        return order


class OrderFlowTests(OrderTestCase):
    def test_full_flow_discounts_everything_exactly_once(self):
        order = self.order()
        self.assertStock(self.masa, 1000)  # Recibido: nada reservado.

        self.advance(order, services.confirm)
        self.assertStock(self.masa, 1000, 300)
        self.assertStock(self.oreo, 12, 3)
        self.assertStock(self.bolsa, 50, 3)
        self.assertStock(self.caja, 5, 1)

        self.advance(order, services.start, services.produce)
        self.assertStock(self.masa, 700)
        self.assertStock(self.oreo, 9)
        self.assertStock(self.galleta, 3, 3)
        self.assertStock(self.bolsa, 50, 3)  # El empaque sale al despachar, no al hornear.

        self.advance(order, services.dispatch)
        self.assertStock(self.galleta, 0)
        self.assertStock(self.bolsa, 47)
        self.assertStock(self.caja, 4)
        self.assertEqual(services.order_cost(order), Decimal("5800"))

        order = self.advance(order, services.finish)
        self.assertEqual(order.status, Status.FINISHED)
        self.assertStock(self.masa, 700)
        self.assertStock(self.bolsa, 47)
        self.assertEqual(reconcile(), [])

        today = date.today()
        summary = period_summary(Period(today, today))
        self.assertEqual((summary["sales"], summary["cost"], summary["gross"]), (27000, Decimal("5800"), Decimal("21200")))

    def test_repeating_or_skipping_a_step_is_rejected(self):
        order = self.order()
        with self.assertRaises(DomainError):
            services.dispatch(order, self.user)
        self.advance(order, services.confirm, services.start)
        with self.assertRaises(DomainError):
            services.dispatch(order, self.user)  # Falta registrar el horneado.
        self.advance(order, services.produce, services.produce, services.dispatch)
        with self.assertRaises(DomainError):
            services.dispatch(order, self.user)
        self.assertStock(self.bolsa, 47)
        self.assertEqual(order.production_runs.count(), 1)

    def test_shortage_blocks_confirmation_without_partial_reservation(self):
        order = self.order(quantity=13)  # Solo hay 12 Oreos.
        with self.assertRaises(ShortageError):
            services.confirm(order, self.user)
        order.refresh_from_db()
        self.assertEqual(order.status, Status.RECEIVED)
        self.assertStock(self.masa, 1000)
        self.assertFalse(order.requirements.exists())

    def test_two_orders_cannot_reserve_the_same_stock(self):
        first, second = self.order(quantity=8, box=False), self.order(quantity=8, box=False)
        services.confirm(first, self.user)
        with self.assertRaises(ShortageError):
            services.confirm(second, self.user)
        self.assertStock(self.oreo, 12, 8)

    def test_ready_cookies_are_used_before_ingredients(self):
        record_movement(item=self.galleta, quantity=2, kind=StockMovement.Kind.OPENING, key="listas", user=self.user, unit_cost=1500)
        order = self.advance(self.order(), services.confirm)
        self.assertStock(self.galleta, 2, 2)
        self.assertStock(self.masa, 1000, 100)  # Ingredientes solo para la que falta.
        self.advance(order, services.start, services.produce, services.dispatch)
        self.assertStock(self.galleta, 0)
        self.assertStock(self.masa, 900)

    def test_cancel_before_baking_releases_everything(self):
        order = self.advance(self.order(), services.confirm)
        services.cancel(order, self.user, "El cliente desistió")
        for item, stock in ((self.masa, 1000), (self.oreo, 12), (self.bolsa, 50), (self.caja, 5)):
            self.assertStock(item, stock)

    def test_cancel_after_baking_keeps_cookies_and_does_not_restore_ingredients(self):
        order = self.advance(self.order(), services.confirm, services.start, services.produce)
        with self.assertRaises(DomainError):
            services.cancel(order, self.user, "")
        services.cancel(order, self.user, "No pasó a recoger")
        self.assertStock(self.masa, 700)
        self.assertStock(self.galleta, 3)
        self.assertStock(self.bolsa, 50)

    def test_recipe_change_does_not_affect_confirmed_order(self):
        order = self.advance(self.order(), services.confirm)
        save_new_version(output=self.galleta, yield_quantity=1, lines=[line(self.masa, 200)], user=self.user)
        self.advance(order, services.start, services.produce)
        self.assertStock(self.masa, 700)

    def test_price_change_does_not_affect_existing_order(self):
        order = self.order()
        self.flavor.price = 12000
        self.flavor.save()
        order.refresh_from_db()
        self.assertEqual(order.total, 27000)


class PaymentTests(OrderTestCase):
    def pay(self, order, amount, token=None):
        return services.add_payment(order=order, user=self.user, token=token or uuid.uuid4(), amount=amount)

    def test_prepaid_order_needs_full_payment_before_confirming(self):
        order = self.order(terms=Order.Terms.PREPAID)
        self.pay(order, 10000)
        with self.assertRaises(DomainError):
            services.confirm(order, self.user)
        self.pay(order, 17000)
        self.assertEqual(self.advance(order, services.confirm).status, Status.CONFIRMED)
        self.assertEqual(order.payment_status, "Pagado")

    def test_payment_is_not_duplicated_and_cannot_exceed_balance(self):
        order, token = self.order(), uuid.uuid4()
        self.pay(order, 27000, token)
        self.pay(order, 27000, token)
        self.assertEqual(order.paid_amount, 27000)
        with self.assertRaises(DomainError):
            self.pay(order, 1)


class ViewTests(OrderTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)

    def test_every_page_renders(self):
        order = self.advance(self.order(), services.confirm, services.start, services.produce, services.dispatch)
        run, draft = order.production_runs.get(), self.order()
        pages = [
            "dashboard:home", "dashboard:capacity", "orders:board", "orders:list", "orders:create", "customers:list",
            "customers:create", "recipes:list", "recipes:flavor_create", "production:list", "production:create",
            "inventory:list", "inventory:create", "packaging:list", "packaging:create", "purchases:list",
            "purchases:create", "purchases:suppliers", "finance:home", "finance:expense_create", "accounts:users",
            "accounts:user_create", "accounts:password",
        ]
        urls = [reverse(name) for name in pages] + [
            order.get_absolute_url(), draft.get_absolute_url(), run.get_absolute_url(),
            reverse("orders:print", args=[order.pk]), reverse("orders:edit", args=[draft.pk]),
            reverse("orders:packaging", args=[draft.pk]), self.customer.get_absolute_url(),
            self.masa.get_absolute_url(), self.flavor.get_absolute_url(),
            reverse("recipes:recipe_edit", args=[self.galleta.pk]), reverse("finance:cash_edit", args=["nequi"]),
            reverse("production:create") + f"?recipe={run.recipe_id}&quantity=2",
            reverse("dashboard:capacity") + f"?q{self.flavor.pk}=20", reverse("inventory:list") + "?estado=bajo&q=x",
            reverse("orders:list") + "?q=ORD-0001&fecha=no-es-fecha", reverse("dashboard:home") + "?desde=2026-01-01&hasta=2026-12-31",
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def order_data(self, **changes):
        today = date.today().isoformat()
        return {
            "token": uuid.uuid4(), "new_name": "Persona Inventada", "new_phone": "3000000000", "channel": "whatsapp",
            "order_date": today, "delivery_date": today, "mode": "domicilio", "address": "Calle falsa 123",
            "terms": "contraentrega", "discount": 0, "delivery_fee": 5000, "lines-TOTAL_FORMS": 2,
            "lines-INITIAL_FORMS": 0, "lines-0-flavor": self.flavor.pk, "lines-0-quantity": 2,
            "lines-1-flavor": "", "lines-1-quantity": 1, **changes,
        }

    def test_creating_an_order_from_the_form_twice_saves_it_once(self):
        data = self.order_data()
        first = self.client.post(reverse("orders:create"), data)
        self.client.post(reverse("orders:create"), data)
        order = Order.objects.get(customer__name="Persona Inventada")
        self.assertRedirects(first, order.get_absolute_url())
        self.assertEqual((order.total, Customer.objects.filter(name="Persona Inventada").count()), (23000, 1))

    def test_order_form_rejects_missing_lines_and_address(self):
        response = self.client.post(reverse("orders:create"), self.order_data(address="", **{"lines-0-flavor": ""}))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Order.objects.exists())

    def test_purchase_form_adds_stock_with_presentation_and_void_removes_it(self):
        unit = self.masa.purchase_units.create(name="Bloque 500 g", factor=500)
        data = {
            "token": uuid.uuid4(), "date": date.today().isoformat(), "method": "nequi", "lines-TOTAL_FORMS": 1,
            "lines-INITIAL_FORMS": 0, "lines-0-item": self.masa.pk, "lines-0-presentation": unit.pk,
            "lines-0-quantity": 2, "lines-0-total": 14000,
        }
        self.client.post(reverse("purchases:create"), data)
        self.client.post(reverse("purchases:create"), data)
        self.assertStock(self.masa, 2000)
        self.assertEqual(self.balance(self.masa).avg_cost, Decimal("12"))
        purchase = self.masa.movements.filter(kind="COMPRA").get()
        self.client.post(reverse("purchases:void", args=[purchase.source_id]), {"reason": "Se registró por error"})
        self.assertStock(self.masa, 1000)
        self.assertEqual(self.balance(self.masa).avg_cost, Decimal("10"))

    def test_board_action_moves_the_order(self):
        order = self.order()
        self.client.post(reverse("orders:action", args=[order.pk, "confirmar"]), {"next": "board"})
        order.refresh_from_db()
        self.assertEqual(order.status, Status.CONFIRMED)
        self.assertEqual(self.client.post(reverse("orders:action", args=[order.pk, "inventado"])).status_code, 404)

    def test_access_control(self):
        self.client.logout()
        self.assertRedirects(self.client.get("/"), "/cuenta/entrar/?next=/")
        self.client.force_login(User.objects.create_user("operadora", password="clave-de-prueba"))
        self.assertEqual(self.client.get(reverse("orders:board")).status_code, 200)
        for name in ("finance:home", "accounts:users", "recipes:flavor_create"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 403)
