from django import forms

from apps.core.formsets import LinesFormSet
from apps.customers.models import Customer
from apps.packaging.forms import packaging_items
from apps.recipes.models import Flavor

from .models import Order, OrderLine, OrderPackaging, Payment


def date_input():
    return forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class OrderForm(forms.ModelForm):
    """Permite elegir un cliente existente o escribir uno nuevo en el mismo formulario."""

    token = forms.UUIDField(widget=forms.HiddenInput)
    new_name = forms.CharField(label="Nombre", max_length=120, required=False)
    new_phone = forms.CharField(label="Teléfono", max_length=30, required=False)

    class Meta:
        model = Order
        fields = [
            "customer", "channel", "order_date", "delivery_date", "delivery_time", "mode", "address",
            "terms", "discount", "delivery_fee", "notes",
        ]
        widgets = {
            "order_date": date_input(),
            "delivery_date": date_input(),
            "delivery_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["customer"].required = False
        self.fields["customer"].empty_label = "Cliente nuevo"
        self.fields["token"].initial = self.instance.token

    def clean(self):
        data = super().clean()
        if not data.get("customer") and not data.get("new_name"):
            self.add_error("new_name", "Elige un cliente o escribe el nombre de uno nuevo.")
        if data.get("order_date") and data.get("delivery_date") and data["delivery_date"] < data["order_date"]:
            self.add_error("delivery_date", "La entrega no puede ser anterior al pedido.")
        if data.get("mode") == Order.Mode.DELIVERY and not data.get("address"):
            customer = data.get("customer")
            if customer and customer.address:
                data["address"] = customer.address
            else:
                self.add_error("address", "Escribe la dirección para el domicilio.")
        return data

    def build(self):
        """Devuelve el pedido sin guardar, creando el cliente si es nuevo."""
        order, data = self.save(commit=False), self.cleaned_data
        if not order.pk:
            order.token = data["token"]
        if not data.get("customer"):
            order.customer = Customer.objects.create(
                name=data["new_name"], phone=data["new_phone"], address=data["address"]
            )
        return order


class FlavorSelect(forms.Select):
    """Incluye el precio en cada opción para calcular el total en pantalla."""

    def create_option(self, name, value, *args, **kwargs):
        option = super().create_option(name, value, *args, **kwargs)
        if value:
            option["attrs"]["data-price"] = value.instance.price
        return option


class OrderLineForm(forms.ModelForm):
    class Meta:
        model = OrderLine
        fields = ["flavor", "quantity"]
        widgets = {"flavor": FlavorSelect}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["flavor"].queryset = Flavor.objects.filter(is_active=True)


class OrderLines(LinesFormSet):
    unique_field = "flavor"
    empty_message = "Agrega al menos un sabor."


def _factory(model, form=None, formset=LinesFormSet, **kwargs):
    if form:
        kwargs["form"] = form
    return forms.inlineformset_factory(Order, model, formset=formset, extra=0, **kwargs)


OrderLineFormSet = _factory(OrderLine, OrderLineForm, OrderLines, min_num=1)


class PackagingLineForm(forms.ModelForm):
    class Meta:
        model = OrderPackaging
        fields = ["item", "quantity"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["item"].queryset = packaging_items()


PackagingFormSet = _factory(OrderPackaging, PackagingLineForm, min_num=1)


def lines_formset(factory, prefix, data=None, initial=None):
    """Formset sin instancia: al guardar se reemplazan las líneas completas."""
    formset = factory(data, queryset=factory.model.objects.none(), initial=initial, prefix=prefix)
    formset.extra = max(len(initial or []) - 1, 0)
    return formset


class PaymentForm(forms.ModelForm):
    token = forms.UUIDField(widget=forms.HiddenInput)

    class Meta:
        model = Payment
        fields = ["amount", "method", "date", "reference"]
        widgets = {"date": date_input()}
