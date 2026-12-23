from django.urls import path

from . import views

app_name = "production"
urlpatterns = [
    path("", views.RunList.as_view(), name="list"),
    path("nueva/", views.RunCreate.as_view(), name="create"),
    path("<int:pk>/", views.RunDetail.as_view(), name="detail"),
]
