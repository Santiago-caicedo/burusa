from django.urls import path

from . import views

app_name = "dashboard"
urlpatterns = [
    path("", views.Home.as_view(), name="home"),
    path("capacidad/", views.Capacity.as_view(), name="capacity"),
]
