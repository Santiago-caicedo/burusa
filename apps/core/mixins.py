from django.contrib.auth.mixins import UserPassesTestMixin
from django.contrib.messages.views import SuccessMessageMixin


class AdminRequiredMixin(UserPassesTestMixin):
    """Solo administradores (rol administrador o superusuario)."""

    raise_exception = True

    def test_func(self):
        return self.request.user.is_admin


class FormPageMixin(SuccessMessageMixin):
    """Página de formulario estándar: título, texto del botón y enlace para volver."""

    template_name = "core/form.html"
    page_title = ""
    submit_label = "Guardar"
    success_message = "Cambios guardados."

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            page_title=self.page_title,
            submit_label=self.submit_label,
            back_url=self.success_url,
            **kwargs,
        )
