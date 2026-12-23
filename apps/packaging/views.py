from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from apps.core.mixins import AdminRequiredMixin, FormPageMixin

from .forms import PackagingRuleForm
from .models import PackagingRule


class RuleList(ListView):
    queryset = PackagingRule.objects.select_related("item__balance")
    template_name = "packaging/rule_list.html"


class RuleCreate(AdminRequiredMixin, FormPageMixin, CreateView):
    model = PackagingRule
    form_class = PackagingRuleForm
    success_url = reverse_lazy("packaging:list")
    page_title = "Nueva regla de empaque"
    submit_label = "Crear regla"
    success_message = "Regla creada."


class RuleEdit(AdminRequiredMixin, FormPageMixin, UpdateView):
    model = PackagingRule
    form_class = PackagingRuleForm
    success_url = reverse_lazy("packaging:list")
    page_title = "Editar regla de empaque"


class RuleDelete(AdminRequiredMixin, DeleteView):
    model = PackagingRule
    http_method_names = ["post"]
    success_url = reverse_lazy("packaging:list")
