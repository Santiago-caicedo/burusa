from django.urls import path

from . import views

app_name = "finance"
urlpatterns = [
    path("", views.FinanceHome.as_view(), name="home"),
    path("gastos/nuevo/", views.ExpenseCreate.as_view(), name="expense_create"),
    path("gastos/<int:pk>/", views.ExpenseEdit.as_view(), name="expense_edit"),
    path("gastos/<int:pk>/eliminar/", views.ExpenseDelete.as_view(), name="expense_delete"),
    path("base/<str:method>/", views.CashAccountEdit.as_view(), name="cash_edit"),
]
