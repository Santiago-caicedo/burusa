import uuid

from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import DetailView, ListView, TemplateView

from apps.core.exceptions import DomainError
from apps.core.mixins import AdminRequiredMixin
from apps.core.periods import read_date
from apps.packaging.services import suggest

from . import services
from .forms import OrderForm, OrderLineFormSet, PackagingFormSet, PaymentForm, lines_formset
from .models import Order, Payment

Status = Order.Status

# Acción principal disponible en cada estado: (nombre en la URL, texto del botón)
NEXT_ACTION = {
    Status.RECEIVED: ("confirmar", "Confirmar y reservar"),
    Status.CONFIRMED: ("preparar", "Iniciar preparación"),
    Status.PREPARING: ("despachar", "Despachar"),
    Status.DISPATCHED: ("finalizar", "Confirmar entrega"),
}


def next_action(order):
    if order.status == Status.PREPARING and any(not line.is_produced for line in order.lines.all()):
        return "hornear", "Registrar horneado"
    return NEXT_ACTION.get(order.status)


def summaries():
    return Order.objects.with_paid().select_related("customer").prefetch_related("lines__flavor")


class OrderBoard(TemplateView):
    template_name = "orders/board.html"

    def get_context_data(self, **kwargs):
        columns = {s: [] for s in Status if s not in (Status.FINISHED, Status.CANCELLED)}
        for order in summaries().open().order_by("delivery_date", "delivery_time", "id"):
            order.action = next_action(order)
            columns[Status(order.status)].append(order)
        return super().get_context_data(
            columns=[{"label": s.label, "orders": orders} for s, orders in columns.items()], **kwargs
        )


class OrderList(ListView):
    template_name = "orders/order_list.html"
    paginate_by = 50

    def get_queryset(self):
        params, orders = self.request.GET, summaries()
        if params.get("estado") in Status.values:
            orders = orders.filter(status=params["estado"])
        if day := read_date(params.get("fecha")):
            orders = orders.filter(Q(order_date=day) | Q(delivery_date=day))
        if q := params.get("q", "").strip():
            match = Q(customer__name__icontains=q) | Q(customer__phone__icontains=q)
            number = q.upper().removeprefix("ORD-").lstrip("0")
            if number.isdigit():
                match |= Q(pk=int(number))
            orders = orders.filter(match)
        return orders

    def get_context_data(self, **kwargs):
        return super().get_context_data(statuses=Status.choices, **kwargs)


class OrderEditor(View):
    """Crea (sin pk) o edita un pedido recibido."""

    def dispatch(self, request, *args, pk=None, **kwargs):
        self.order = get_object_or_404(Order, pk=pk) if pk else None
        if self.order and not self.order.is_editable:
            messages.error(request, "Solo se puede editar un pedido recibido.")
            return redirect(self.order)
        return super().dispatch(request, *args, **kwargs)

    def render(self, form, formset):
        context = {"form": form, "formset": formset, "order": self.order}
        return render(self.request, "orders/order_form.html", context)

    def get(self, request):
        initial = list(self.order.lines.values("flavor", "quantity")) if self.order else None
        form = OrderForm(instance=self.order, initial={"customer": request.GET.get("cliente")} if not self.order else None)
        return self.render(form, lines_formset(OrderLineFormSet, "lines", initial=initial))

    def post(self, request):
        form = OrderForm(request.POST, instance=self.order)
        formset = lines_formset(OrderLineFormSet, "lines", request.POST)
        if not (form.is_valid() and formset.is_valid()):
            return self.render(form, formset)
        # Doble clic: el pedido ya se guardó; no se crea otra vez el cliente.
        if not self.order and (saved := Order.objects.filter(token=form.cleaned_data["token"]).first()):
            return redirect(saved)
        try:
            with transaction.atomic():
                order = services.save_order(order=form.build(), lines=formset.rows(), user=request.user)
        except DomainError as error:
            form.add_error(None, str(error))
            return self.render(form, formset)
        messages.success(request, f"Pedido {order.code} guardado.")
        return redirect(order)


class OrderDetail(DetailView):
    queryset = Order.objects.with_paid().select_related("customer", "user")
    template_name = "orders/order_detail.html"
    context_object_name = "order"

    def get_context_data(self, **kwargs):
        order = self.object
        context = {
            "action": next_action(order),
            "can_cancel": Status.CANCELLED in services.TRANSITIONS[order.status],
            "payment_form": PaymentForm(initial={"amount": order.due, "token": uuid.uuid4()}),
        }
        if order.is_editable:
            plan = services.build_plan(order)
            needs = services.total_by_item(plan["needs"])
            context["plan"] = plan
            context["needs"] = [
                {"item": item, "required": amount, "available": item.balance.available,
                 "missing": max(amount - item.balance.available, 0)}
                for item, amount in sorted(needs.items(), key=lambda row: row[0].name)
            ]
            context["has_shortage"] = any(row["missing"] for row in context["needs"]) or plan["problems"]
        else:
            context["requirements"] = order.requirements.select_related("item")
            cost = services.order_cost(order)
            context["cost"] = cost
            if cost is not None:
                context["profit"] = order.net_sales - cost
        return super().get_context_data(**context, **kwargs)


class OrderAction(View):
    """Todas las transiciones pasan por aquí y por los servicios de dominio."""

    ACTIONS = {
        "confirmar": (services.confirm, "confirmado; inventario reservado."),
        "preparar": (services.start, "en preparación."),
        "hornear": (services.produce, "horneado; galletas listas para empacar."),
        "despachar": (services.dispatch, "despachado; inventario descontado."),
        "finalizar": (services.finish, "entregado."),
    }

    def post(self, request, pk, action):
        order = get_object_or_404(Order, pk=pk)
        if action != "cancelar" and action not in self.ACTIONS:
            raise Http404
        try:
            if action == "cancelar":
                services.cancel(order, request.user, request.POST.get("reason", "").strip())
                messages.success(request, f"{order.code} cancelado; se liberó lo reservado.")
                if order.paid_amount:
                    messages.warning(request, "Este pedido tiene pagos. Revierte el pago si devolviste el dinero.")
            else:
                function, text = self.ACTIONS[action]
                function(order, request.user)
                messages.success(request, f"{order.code} {text}")
        except DomainError as error:
            messages.error(request, str(error))
            return redirect(order)
        return redirect("orders:board" if request.POST.get("next") == "board" else order)


class OrderPackagingEdit(View):
    def dispatch(self, request, *args, pk, **kwargs):
        self.order = get_object_or_404(Order, pk=pk)
        if not self.order.is_editable:
            messages.error(request, "El empaque se define antes de confirmar el pedido.")
            return redirect(self.order)
        return super().dispatch(request, *args, **kwargs)

    def render(self, formset, warning=""):
        context = {"order": self.order, "formset": formset, "warning": warning}
        return render(self.request, "orders/packaging_form.html", context)

    def get(self, request):
        initial, warning = list(self.order.packaging.values("item", "quantity")), ""
        if not initial:
            plan, warning = suggest(self.order.cookie_count)
            initial = [{"item": item.pk, "quantity": amount} for item, amount in plan.items()]
        return self.render(lines_formset(PackagingFormSet, "lines", initial=initial), warning)

    def post(self, request):
        formset = lines_formset(PackagingFormSet, "lines", request.POST)
        if not formset.is_valid():
            return self.render(formset)
        try:
            services.set_packaging(self.order, formset.rows())
            messages.success(request, "Empaque guardado.")
        except DomainError as error:
            messages.error(request, str(error))
        return redirect(self.order)


class OrderPrint(DetailView):
    queryset = Order.objects.with_paid().select_related("customer").prefetch_related("lines__flavor")
    template_name = "orders/print.html"


class PaymentCreate(View):
    def post(self, request, pk):
        order, form = get_object_or_404(Order, pk=pk), PaymentForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Revisa el pago: " + " ".join(e for errors in form.errors.values() for e in errors))
            return redirect(order)
        try:
            services.add_payment(order=order, user=request.user, **form.cleaned_data)
            messages.success(request, "Pago registrado.")
        except DomainError as error:
            messages.error(request, str(error))
        return redirect(order)


class PaymentReverse(AdminRequiredMixin, View):
    def post(self, request, pk):
        payment = get_object_or_404(Payment, pk=pk)
        payment.is_reversed = True
        payment.save()
        messages.success(request, "Pago revertido.")
        return redirect(payment.order)
