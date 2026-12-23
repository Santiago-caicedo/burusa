from django.shortcuts import get_object_or_404
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, TemplateView, UpdateView

from apps.core.mixins import AdminRequiredMixin, FormPageMixin
from apps.core.models import PaymentMethod
from apps.core.periods import Period
from apps.recipes.models import Flavor
from apps.recipes.services import flavor_economics

from . import services
from .forms import CashAccountForm, ExpenseForm
from .models import CashAccount, Expense


class FinanceHome(AdminRequiredMixin, TemplateView):
    template_name = "finance/home.html"

    def get_context_data(self, **kwargs):
        period = Period.from_request(self.request)
        units = services.units_by_flavor(period)
        margins = [flavor_economics(f) for f in Flavor.objects.filter(is_active=True).select_related("item__balance")]
        for row in margins:
            row["units"] = units[row["flavor"].pk]
        margins.sort(key=lambda r: (r["margin"] is not None, r["margin"]), reverse=True)
        return super().get_context_data(
            period=period, summary=services.period_summary(period), balances=services.cash_balances(),
            margins=margins, expenses=Expense.objects.filter(date__range=(period.start, period.end)), **kwargs,
        )


class ExpenseCreate(AdminRequiredMixin, FormPageMixin, CreateView):
    model = Expense
    form_class = ExpenseForm
    success_url = reverse_lazy("finance:home")
    page_title = "Registrar gasto"
    submit_label = "Registrar gasto"
    success_message = "Gasto registrado."

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)


class ExpenseEdit(AdminRequiredMixin, FormPageMixin, UpdateView):
    model = Expense
    form_class = ExpenseForm
    success_url = reverse_lazy("finance:home")
    page_title = "Editar gasto"


class ExpenseDelete(AdminRequiredMixin, DeleteView):
    model = Expense
    http_method_names = ["post"]
    success_url = reverse_lazy("finance:home")


class CashAccountEdit(AdminRequiredMixin, FormPageMixin, UpdateView):
    form_class = CashAccountForm
    success_url = reverse_lazy("finance:home")

    def get_object(self, queryset=None):
        method = self.kwargs["method"]
        if method not in PaymentMethod.values:
            return get_object_or_404(CashAccount, method=method)
        return CashAccount.objects.get_or_create(method=method)[0]

    @property
    def page_title(self):
        return f"Base inicial: {PaymentMethod(self.kwargs['method']).label}"
