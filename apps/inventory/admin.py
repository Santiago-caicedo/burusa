from django.contrib import admin

from .models import Category, Item, PurchaseUnit, StockMovement

admin.site.register(Category)


class PurchaseUnitInline(admin.TabularInline):
    model = PurchaseUnit
    extra = 0


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ["sku", "name", "kind", "unit", "is_active"]
    list_filter = ["kind", "is_active"]
    search_fields = ["sku", "name"]
    inlines = [PurchaseUnitInline]


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    """Solo consulta: el inventario se modifica desde los servicios."""

    list_display = ["occurred_at", "item", "kind", "quantity", "balance_after", "user"]
    list_filter = ["kind"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
