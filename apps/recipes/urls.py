from django.urls import path

from . import views

app_name = "recipes"
urlpatterns = [
    path("", views.FlavorList.as_view(), name="list"),
    path("nuevo/", views.FlavorCreate.as_view(), name="flavor_create"),
    path("<int:pk>/editar/", views.FlavorEdit.as_view(), name="flavor_edit"),
    # Las recetas se identifican por el artículo que producen.
    path("receta/<int:pk>/", views.RecipeDetail.as_view(), name="detail"),
    path("receta/<int:pk>/editar/", views.RecipeEdit.as_view(), name="recipe_edit"),
]
