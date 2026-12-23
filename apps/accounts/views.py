from django.contrib import messages
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView

from apps.core.mixins import AdminRequiredMixin, FormPageMixin

from .forms import UserCreateForm, UserEditForm
from .models import User


class UserList(AdminRequiredMixin, ListView):
    queryset = User.objects.order_by("username")
    template_name = "accounts/user_list.html"


class UserCreate(AdminRequiredMixin, FormPageMixin, CreateView):
    model = User
    form_class = UserCreateForm
    success_url = reverse_lazy("accounts:users")
    page_title = "Nuevo usuario"
    submit_label = "Crear usuario"
    success_message = "Usuario creado."


class UserEdit(AdminRequiredMixin, FormPageMixin, UpdateView):
    model = User
    form_class = UserEditForm
    success_url = reverse_lazy("accounts:users")
    page_title = "Editar usuario"

    def form_valid(self, form):
        # Evita que alguien se quite a sí mismo el acceso por accidente.
        user = form.instance
        if user.pk == self.request.user.pk and not (user.is_active and user.is_admin):
            messages.error(self.request, "No puedes desactivarte ni quitarte el rol de administrador.")
            return self.form_invalid(form)
        return super().form_valid(form)
