import uuid

from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.core.exceptions import DomainError
from apps.core.mixins import AdminRequiredMixin, FormPageMixin
from apps.core.models import PaymentMethod
from apps.core.periods import Period

from . import services
from .forms import PurchaseForm, PurchaseLineFormSet, SupplierForm
from .models import Purchase, Supplier


class PurchaseList(ListView):
    template_name = "purchases/purchase_list.html"

    def get_queryset(self):
        self.period = Period.from_request(self.request)
        purchases = Purchase.objects.filter(date__range=(self.period.start, self.period.end))
        if method := self.request.GET.get("pago"):
            purchases = purchases.filter(method=method)
        return purchases.select_related("supplier").prefetch_related("lines__item")

    def get_context_data(self, **kwargs):
        valid = self.object_list.filter(is_void=False)
        by_method = dict(valid.order_by().values_list("method").annotate(Sum("total")))
        return super().get_context_data(
            period=self.period, methods=PaymentMethod.choices, count=valid.count(),
            total=sum(by_method.values()),
            by_method=[(label, by_method.get(value, 0)) for value, label in PaymentMethod.choices],
            **kwargs,
        )


class PurchaseCreate(View):
    def render(self, form, formset):
        return render(self.request, "purchases/purchase_form.html", {"form": form, "formset": formset})

    def get(self, request):
        return self.render(PurchaseForm(initial={"token": uuid.uuid4()}), PurchaseLineFormSet(prefix="lines"))

    def post(self, request):
        form, formset = PurchaseForm(request.POST), PurchaseLineFormSet(request.POST, prefix="lines")
        if not (form.is_valid() and formset.is_valid()):
            return self.render(form, formset)
        try:
            purchase = services.register_purchase(
                purchase=form.save(commit=False), lines=formset.rows(),
                user=request.user, token=form.cleaned_data["token"],
            )
        except DomainError as error:
            form.add_error(None, str(error))
            return self.render(form, formset)
        messages.success(request, f"{purchase.code} registrada e inventario actualizado.")
        return redirect(purchase)


class PurchaseDetail(DetailView):
    queryset = Purchase.objects.select_related("supplier", "user").prefetch_related("lines__item", "lines__presentation")
    template_name = "purchases/purchase_detail.html"


class PurchaseVoid(AdminRequiredMixin, View):
    def post(self, request, pk):
        purchase = get_object_or_404(Purchase, pk=pk)
        try:
            services.void_purchase(purchase, user=request.user, reason=request.POST.get("reason", "").strip())
            messages.success(request, f"{purchase.code} anulada; se retiró del inventario.")
        except DomainError as error:
            messages.error(request, str(error))
        return redirect(purchase)


class SupplierList(ListView):
    template_name = "purchases/supplier_list.html"
    queryset = Supplier.objects.annotate(
        purchase_count=Count("purchases", filter=Q(purchases__is_void=False)),
        spent=Sum("purchases__total", filter=Q(purchases__is_void=False)),
    )


class SupplierCreate(FormPageMixin, CreateView):
    model = Supplier
    form_class = SupplierForm
    success_url = reverse_lazy("purchases:suppliers")
    page_title = "Nuevo proveedor"
    submit_label = "Crear proveedor"
    success_message = "Proveedor creado."


class SupplierEdit(FormPageMixin, UpdateView):
    model = Supplier
    form_class = SupplierForm
    success_url = reverse_lazy("purchases:suppliers")
    page_title = "Editar proveedor"
