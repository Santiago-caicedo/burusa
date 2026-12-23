from django.urls import path

from . import views

app_name = "packaging"
urlpatterns = [
    path("", views.RuleList.as_view(), name="list"),
    path("nueva/", views.RuleCreate.as_view(), name="create"),
    path("<int:pk>/", views.RuleEdit.as_view(), name="edit"),
    path("<int:pk>/eliminar/", views.RuleDelete.as_view(), name="delete"),
]
