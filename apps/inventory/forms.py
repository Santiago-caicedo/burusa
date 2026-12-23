from decimal import Decimal

from django import forms

from .models import Item, PurchaseUnit, StockMovement


class ItemForm(forms.ModelForm):
    class Meta:
        model = Item
        fields = ["name", "sku", "kind", "category", "unit", "min_stock", "reference_cost", "is_active", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 2})}

    def clean_unit(self):
        unit = self.cleaned_data["unit"]
        if self.instance.pk and unit != self.instance.unit and self.instance.movements.exists():
            raise forms.ValidationError("No se puede cambiar la unidad: el artículo ya tiene movimientos.")
        return unit


class PurchaseUnitForm(forms.ModelForm):
    class Meta:
        model = PurchaseUnit
        fields = ["name", "factor"]


class MovementForm(forms.Form):
    """Entradas y salidas manuales. Las compras van por el módulo de Compras."""

    Kind = StockMovement.Kind
    OPERATIONS = [
        ("opening", "Inventario inicial (suma)"),
        ("adjust_in", "Ajuste por conteo: sobra (suma)"),
        ("adjust_out", "Ajuste por conteo: falta (resta)"),
        ("waste", "Merma o daño (resta)"),
        ("use", "Uso interno u obsequio (resta)"),
    ]
    EFFECT = {
        "opening": (Kind.OPENING, 1),
        "adjust_in": (Kind.ADJUSTMENT, 1),
        "adjust_out": (Kind.ADJUSTMENT, -1),
        "waste": (Kind.WASTE, -1),
        "use": (Kind.USE, -1),
    }

    operation = forms.ChoiceField(label="Operación", choices=OPERATIONS)
    quantity = forms.DecimalField(
        label="Cantidad", min_value=Decimal("0.001"), max_digits=14, decimal_places=3
    )
    unit_cost = forms.DecimalField(
        label="Costo por unidad base", min_value=0, max_digits=16, decimal_places=6, required=False,
        help_text="Solo para entradas. Si lo dejas vacío quedará “sin costo”, no en cero.",
    )
    reason = forms.CharField(label="Motivo", max_length=200)
    token = forms.UUIDField(widget=forms.HiddenInput)

    @property
    def effect(self):
        kind, sign = self.EFFECT[self.cleaned_data["operation"]]
        cost = self.cleaned_data["unit_cost"] if sign > 0 else None
        return {"kind": kind, "quantity": sign * self.cleaned_data["quantity"], "unit_cost": cost}
