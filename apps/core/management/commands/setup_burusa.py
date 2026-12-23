"""Carga inicial: administrador, cuentas y el catálogo tomado del prototipo y de la web.

Es idempotente: si ya hay sabores no vuelve a cargar el catálogo.
Las existencias quedan en cero: el inventario inicial lo registra el propietario.
"""
import shutil
from decimal import Decimal

from decouple import config
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from apps.accounts.models import User
from apps.core.models import PaymentMethod
from apps.finance.models import CashAccount
from apps.inventory.models import Item
from apps.recipes.forms import FlavorForm
from apps.recipes.models import Flavor, RecipeLine
from apps.recipes.services import save_new_version

BASE = ("Base galleta", "galletas", "1", 1408)
# Recetas del prototipo: (ingrediente, unidad, cantidad por galleta, costo por galleta)
RECIPES = {
    "M&M's": [BASE, ("M&M's", "g", "20", 1600), ("Nutella", "g", "11", 407)],
    "Snickers": [BASE, ("Snickers", "und", "1", 1450), ("Cobertura blanca", "g", "10", 330)],
    "Nutella": [BASE, ("Nutella", "g", "23", 851)],
    "Oreo": [BASE, ("Galleta Oreo", "und", "3.5", 797), ("Masmelo", "g", "4", 103), ("Cobertura blanca", "g", "12", 396)],
    "Macadamia": [BASE, ("Macadamia", "g", "10", 880), ("Cobertura blanca", "g", "35", 1155)],
    "Milo": [BASE, ("Galleta Milo", "und", "1", 254), ("Ganache Milo", "galletas", "1", 2436),
             ("Cobertura chocolate", "und", "1", 500), ("Caja + sticker", "empaque", "1", 450)],
    "Canela Roll": [BASE, ("Canela + azúcar", "galletas", "1", 87), ("Frosting crema queso", "galletas", "1", 1977)],
    "Maracuyá": [BASE, ("Ganache maracuyá", "galletas", "1", 887), ("Chocolate rayas", "und", "1", 1000)],
    "Klim": [BASE, ("Relleno Klim", "galletas", "1", 1366), ("Leche condensada", "g", "25", 333), ("Leche Klim", "g", "25", 825)],
    "Black Chocolate": [BASE, ("Ganache chocolate", "galletas", "1", 2061), ("Barquillo chocolate", "und", "0.5", 217), ("Cocoa", "g", "5", 283)],
    "Amapola Limón": [BASE, ("Amapola", "g", "5", 240), ("Limón", "und", "1", 200), ("Cobertura blanca", "g", "10", 330), ("Arequipe café", "galletas", "1", 554)],
    "Red Velvet": [BASE, ("Frosting queso crema", "galletas", "1", 414), ("Cocoa", "g", "5", 283), ("Colorante rojo", "und", "1", 300), ("Chips chocolate", "g", "1", 40)],
    "Birthday Cake": [BASE, ("Lluvia colores", "g", "14", 504), ("Frosting queso crema", "galletas", "1", 168)],
    "Mora Pasión": [BASE, ("Dulce mora", "galletas", "1", 140), ("Frosting queso crema", "galletas", "1", 188)],
}
# Catálogo público de la web: (nombre, foto, precio, receta del prototipo, descripción)
FLAVORS = [
    ("Mora Pasión", "mora-pasion", 7000, "Mora Pasión", "Galleta de vainilla rellena de confitura de mora, frosting de queso crema y arequipe, con topping de oblea."),
    ("Amapola-Limón", "amapola-limon", 7000, "Amapola Limón", "Galleta de vainilla-limón y semillas de amapola, rellena de arequipe-café, con chocolate blanco y ralladura de limón."),
    ("Black Chocolate", "black-chocolate", 7000, "Black Chocolate", "Galleta de chocolate oscuro rellena de ganache de chocolate, con topping de barquillo de chocolate."),
    ("Cheesecake de Maracuyá", "cheesecake-maracuya", 7000, "Maracuyá", "Galleta de vainilla rellena con un cremoso cheesecake de maracuyá y recubierta de chocolate."),
    ("Birthday Cake", "birthday-cake", 7000, "Birthday Cake", "Galleta de vainilla rellena de frosting de queso crema, bañada en una lluvia dulce de colores."),
    ("Red Velvet", "red-velvet", 7000, "Red Velvet", "Galleta de Red Velvet con chunks de chocolate blanco, rellena de frosting de queso crema, con chips de chocolate."),
    ("Nutella", "nutella", 7000, "Nutella", "Galleta de vainilla rellena de Nutella, con topping de cobertura de chocolate."),
    ("M&M’s", "mms", 7000, "M&M's", "Galleta de vainilla y M&M’s rellena de Nutella, con topping de M&M’s."),
    ("Oreo & Marshmallow", "oreo-marshmallow", 7000, "Oreo", "Galleta de vainilla-Oreo rellena de chocolate blanco, con topping de Oreo y malvavisco."),
    ("Volcán de Macadamia", "volcan-macadamia", 7000, "Macadamia", "Galleta de vainilla con trozos de macadamia crocante, rellena de chocolate blanco."),
    ("Snickers", "snickers", 8000, "Snickers", "Galleta de vainilla-caramelo rellena de fudge de caramelo suave, con Snickers y cobertura de chocolate blanco."),
    ("Milo Crunchy", "milo-crunchy", 8000, "Milo", "Galleta sabor Milo rellena de fudge de Milo, cubierta de chocolate y trozos de galleta Milo."),
    ("Canela Roll", "canela-roll", 7000, "Canela Roll", "Galleta de vainilla-canela rellena de salsa de vainilla, con canela pulverizada."),
    # Solo está en el prototipo, no en la web: queda fuera de venta hasta confirmarlo.
    ("Klim", "", 8000, "Klim", ""),
]
# Insumos de la lista de compras del prototipo que no aparecen en recetas: (nombre, tipo, unidad)
RAW, PACK, CLEAN = Item.Kind.RAW, Item.Kind.PACK_RAW, Item.Kind.SUPPLY
SUPPLIES = [
    *[(n, RAW, "g") for n in ("Harina Repostería", "Harina Trigo", "Sal", "Polvo Hornear", "Azúcar Blanca",
      "Azúcar Morena", "Maicena", "Bicarbonato", "Mantequilla", "Azúcar Glass", "Queso Crema", "Cobertura Negra",
      "Mora", "Arequipe", "Café", "Maracuyá", "Milo", "Canela")],
    *[(n, RAW, "ml") for n in ("Esencia Vainilla", "Crema de Leche")],
    ("Huevos", RAW, "und"),
    *[(n, PACK, "und") for n in ("Papel Antigrasa", "Cajas", "Stickers", "Tarritos", "Bolsas Plásticas")],
    *[(n, CLEAN, "und") for n in ("Guantes", "Jabón Loza", "Vinagre Blanco")],
]
PENDING = "Dato del prototipo. Unidad y costo por confirmar."


class Command(BaseCommand):
    help = "Crea el administrador y carga el catálogo inicial de Burusa."

    @transaction.atomic
    def handle(self, *args, **options):
        username = config("ADMIN_USERNAME", default="admin")
        admin = User.objects.filter(username=username).first()
        if not admin:
            admin = User.objects.create_superuser(username, password=config("ADMIN_PASSWORD"), role=User.Role.ADMIN)
            self.stdout.write(f"Administrador “{username}” creado con la clave de .env.")
        for method in PaymentMethod.values:
            CashAccount.objects.get_or_create(method=method)
        if Flavor.objects.exists():
            self.stdout.write("El catálogo ya estaba cargado; no se modificó.")
            return

        items = {}  # (nombre, costo unitario redondeado) -> Item

        def component(name, unit, quantity, cost, flavor_name):
            unit_cost = Decimal(cost) / Decimal(quantity)
            key = (name, round(unit_cost))
            if key not in items:
                portion = unit == "galletas"
                label = f"{name} (porción)" if portion else name
                if any(existing == name for existing, _ in items):
                    label = f"{label} · {flavor_name}"  # misma preparación, otra porción
                kind = Item.Kind.PREPARATION if portion else Item.Kind.PACK_READY if unit == "empaque" else RAW
                items[key] = Item.objects.create(
                    sku=slugify(label).upper()[:40], name=label, kind=kind,
                    unit="g" if unit == "g" else "und", reference_cost=unit_cost, notes=PENDING,
                )
            role = RecipeLine.Role.PACKAGING if unit == "empaque" else RecipeLine.Role.INGREDIENT
            return {"item": items[key], "quantity": Decimal(quantity), "role": role}

        media = settings.MEDIA_ROOT / "flavors"
        media.mkdir(parents=True, exist_ok=True)
        for name, photo, price, recipe_key, description in FLAVORS:
            form = FlavorForm({"name": name, "price": price, "description": description, "is_active": bool(photo)})
            flavor = form.save()
            if photo:
                shutil.copy(settings.BASE_DIR / "static/img/cookies" / f"{photo}.webp", media / f"{photo}.webp")
                flavor.photo = f"flavors/{photo}.webp"
                flavor.save()
            lines = [component(*row, name) for row in RECIPES[recipe_key]]
            save_new_version(output=flavor.item, yield_quantity=Decimal("1"), lines=lines, user=admin,
                             notes="Receta del prototipo, por validar.")

        known = {slugify(name) for name, _ in items}
        for name, kind, unit in SUPPLIES:
            if slugify(name) not in known:
                Item.objects.create(sku=slugify(name).upper(), name=name, kind=kind, unit=unit, notes=PENDING)
        self.stdout.write(self.style.SUCCESS(
            f"Catálogo cargado: {Flavor.objects.count()} sabores y {Item.objects.count()} artículos, con existencias en cero."
        ))
