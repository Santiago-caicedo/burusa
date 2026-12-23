from django.urls import path

from . import views

app_name = "purchases"
urlpatterns = [
    path("", views.PurchaseList.as_view(), name="list"),
    path("nueva/", views.PurchaseCreate.as_view(), name="create"),
    path("<int:pk>/", views.PurchaseDetail.as_view(), name="detail"),
    path("<int:pk>/anular/", views.PurchaseVoid.as_view(), name="void"),
    path("proveedores/", views.SupplierList.as_view(), name="suppliers"),
    path("proveedores/nuevo/", views.SupplierCreate.as_view(), name="supplier_create"),
    path("proveedores/<int:pk>/", views.SupplierEdit.as_view(), name="supplier_edit"),
]
