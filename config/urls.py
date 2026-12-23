from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("", include("apps.dashboard.urls")),
    path("cuenta/", include("apps.accounts.urls")),
    path("inventario/", include("apps.inventory.urls")),
    path("sabores/", include("apps.recipes.urls")),
    path("produccion/", include("apps.production.urls")),
    path("empaques/", include("apps.packaging.urls")),
    path("clientes/", include("apps.customers.urls")),
    path("pedidos/", include("apps.orders.urls")),
    path("compras/", include("apps.purchases.urls")),
    path("finanzas/", include("apps.finance.urls")),
    path("admin/", admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
