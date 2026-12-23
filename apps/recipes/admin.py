from django.contrib import admin

from .models import Flavor


@admin.register(Flavor)
class FlavorAdmin(admin.ModelAdmin):
    list_display = ["name", "price", "is_active"]
    readonly_fields = ["item"]

    def has_add_permission(self, request):
        return False  # Se crea desde el ERP para generar su artículo terminado.
