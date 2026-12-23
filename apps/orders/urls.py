from django.urls import path

from . import views

app_name = "orders"
urlpatterns = [
    path("", views.OrderBoard.as_view(), name="board"),
    path("lista/", views.OrderList.as_view(), name="list"),
    path("nuevo/", views.OrderEditor.as_view(), name="create"),
    path("<int:pk>/", views.OrderDetail.as_view(), name="detail"),
    path("<int:pk>/editar/", views.OrderEditor.as_view(), name="edit"),
    path("<int:pk>/empaque/", views.OrderPackagingEdit.as_view(), name="packaging"),
    path("<int:pk>/comanda/", views.OrderPrint.as_view(), name="print"),
    path("<int:pk>/pago/", views.PaymentCreate.as_view(), name="payment"),
    path("pago/<int:pk>/revertir/", views.PaymentReverse.as_view(), name="payment_reverse"),
    path("<int:pk>/<str:action>/", views.OrderAction.as_view(), name="action"),
]
