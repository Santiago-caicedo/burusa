from django.urls import path

from . import views

app_name = "inventory"
urlpatterns = [
    path("", views.ItemList.as_view(), name="list"),
    path("nuevo/", views.ItemCreate.as_view(), name="create"),
    path("<int:pk>/", views.ItemDetail.as_view(), name="detail"),
    path("<int:pk>/editar/", views.ItemEdit.as_view(), name="edit"),
    path("<int:pk>/presentacion/", views.PurchaseUnitCreate.as_view(), name="unit_create"),
    path("movimiento/<int:pk>/reversar/", views.MovementReverse.as_view(), name="reverse"),
]
