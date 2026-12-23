from django import forms

from apps.core.formsets import LinesFormSet
from apps.inventory.models import Item, PurchaseUnit

from .models import Purchase, PurchaseLine, Supplier


class PurchaseForm(forms.ModelForm):
    token = forms.UUIDField(widget=forms.HiddenInput)

    class Meta:
        model = Purchase
        fields = ["date", "supplier", "method", "document", "notes"]
        widgets = {"date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["supplier"].queryset = Supplier.objects.filter(is_active=True)


class PresentationSelect(forms.Select):
    """Marca cada opción con su artículo para que el navegador muestre solo las que aplican."""

    def create_option(self, name, value, *args, **kwargs):
        option = super().create_option(name, value, *args, **kwargs)
        if value:
            option["attrs"]["data-item"] = value.instance.item_id
        return option


class PurchaseLineForm(forms.ModelForm):
    class Meta:
        model = PurchaseLine
        fields = ["item", "presentation", "quantity", "total"]
        widgets = {"presentation": PresentationSelect}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["item"].queryset = Item.objects.active().exclude(kind=Item.Kind.FINISHED)
        self.fields["presentation"].queryset = PurchaseUnit.objects.select_related("item")
        self.fields["presentation"].empty_label = "En unidad base"

    def clean(self):
        data = super().clean()
        unit, item = data.get("presentation"), data.get("item")
        if unit and item and unit.item_id != item.pk:
            self.add_error("presentation", "Esa presentación es de otro artículo.")
        return data


PurchaseLineFormSet = forms.inlineformset_factory(
    Purchase, PurchaseLine, form=PurchaseLineForm, formset=LinesFormSet, extra=0, min_num=1
)


class SupplierForm(forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ["name", "contact", "notes", "is_active"]
