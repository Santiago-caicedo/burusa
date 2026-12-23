from django.contrib.auth import views as auth
from django.urls import path, reverse_lazy

from . import views

app_name = "accounts"
urlpatterns = [
    path(
        "entrar/",
        auth.LoginView.as_view(template_name="accounts/login.html", redirect_authenticated_user=True),
        name="login",
    ),
    path("salir/", auth.LogoutView.as_view(), name="logout"),
    path(
        "clave/",
        auth.PasswordChangeView.as_view(
            template_name="core/form.html",
            success_url=reverse_lazy("dashboard:home"),
            extra_context={"page_title": "Cambiar contraseña", "submit_label": "Cambiar contraseña"},
        ),
        name="password",
    ),
    path("usuarios/", views.UserList.as_view(), name="users"),
    path("usuarios/nuevo/", views.UserCreate.as_view(), name="user_create"),
    path("usuarios/<int:pk>/", views.UserEdit.as_view(), name="user_edit"),
]
