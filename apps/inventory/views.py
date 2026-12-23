import uuid

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import CreateView, FormView, ListView, UpdateView

from apps.core.exceptions import DomainError
from apps.core.mixins import AdminRequiredMixin, FormPageMixin

from . import services
from .forms import ItemForm, MovementForm, PurchaseUnitForm
from .models import Item, PurchaseUnit, StockMovement


class ItemList(ListView):
    template_name = "inventory/item_list.html"
    paginate_by = 60

    def get_queryset(self):
        params = self.request.GET
        items = Item.objects.select_related("balance", "category")
        if params.get("estado") == "bajo":
            items = items.low_stock()
        elif params.get("estado") != "inactivos":
            items = items.active()
        else:
            items = items.filter(is_active=False)
        if params.get("tipo"):
            items = items.filter(kind=params["tipo"])
        if q := params.get("q", "").strip():
            items = items.filter(Q(name__icontains=q) | Q(sku__icontains=q))
        return items

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            kinds=Item.Kind.choices, low_count=Item.objects.low_stock().count(), **kwargs
        )


class ItemCreate(FormPageMixin, CreateView):
    model = Item
    form_class = ItemForm
    page_title = "Nuevo artículo"
    submit_label = "Crear artículo"
    success_message = "Artículo creado."


class ItemEdit(FormPageMixin, UpdateView):
    model = Item
    form_class = ItemForm
    page_title = "Editar artículo"


class ItemDetail(FormView):
    """Ficha del artículo con su historial y el registro de entradas y salidas."""

    template_name = "inventory/item_detail.html"
    form_class = MovementForm

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)
        self.item = get_object_or_404(Item.objects.select_related("balance"), pk=kwargs["pk"])

    def get_initial(self):
        return {"token": uuid.uuid4(), "unit_cost": self.item.reference_cost}

    def get_context_data(self, **kwargs):
        movements = self.item.movements.select_related("user", "reversed_by", "reverses")
        return super().get_context_data(
            item=self.item, movements=movements[:100], unit_form=PurchaseUnitForm(), **kwargs
        )

    def form_valid(self, form):
        data = form.cleaned_data
        try:
            services.record_movement(
                item=self.item, key=f"manual:{data['token']}", user=self.request.user,
                reason=data["reason"], source_type="manual", **form.effect,
            )
        except DomainError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        messages.success(self.request, "Movimiento registrado.")
        return redirect(self.item)


class PurchaseUnitCreate(CreateView):
    model = PurchaseUnit
    form_class = PurchaseUnitForm
    http_method_names = ["post"]

    def form_valid(self, form):
        item = get_object_or_404(Item, pk=self.kwargs["pk"])
        if item.purchase_units.filter(name=form.cleaned_data["name"]).exists():
            messages.error(self.request, "Ya existe una presentación con ese nombre.")
        else:
            form.instance.item = item
            form.save()
            messages.success(self.request, "Presentación agregada.")
        return redirect(item)

    def form_invalid(self, form):
        messages.error(self.request, "Revisa la presentación: falta el nombre o el contenido.")
        return redirect("inventory:detail", self.kwargs["pk"])


class MovementReverse(AdminRequiredMixin, View):
    def post(self, request, pk):
        movement = get_object_or_404(StockMovement, pk=pk)
        if not movement.can_reverse:
            messages.error(request, "Este movimiento se corrige desde su compra, producción o pedido.")
        else:
            try:
                services.reverse_movement(movement, user=request.user, reason="Corrección manual")
                messages.success(request, "Movimiento reversado.")
            except DomainError as error:
                messages.error(request, str(error))
        return redirect(movement.item)
