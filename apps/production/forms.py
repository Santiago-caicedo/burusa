from decimal import Decimal

from django import forms

from apps.recipes.models import RecipeVersion

QUANTITY = {"max_digits": 14, "decimal_places": 3}


class PlanForm(forms.Form):
    """Paso 1: qué se produjo y cuánto se planeaba."""

    recipe = forms.ModelChoiceField(
        label="Qué vas a producir",
        queryset=RecipeVersion.objects.filter(is_current=True, output__is_active=True).select_related("output"),
    )
    quantity = forms.DecimalField(label="Cantidad planeada", min_value=Decimal("0.001"), **QUANTITY)


class RunForm(forms.Form):
    """Paso 2: consumo y rendimiento reales."""

    token = forms.UUIDField(widget=forms.HiddenInput)
    actual_quantity = forms.DecimalField(label="Cantidad obtenida", min_value=Decimal("0.001"), **QUANTITY)
    notes = forms.CharField(
        label="Motivo de merma o notas", max_length=200, required=False,
        help_text="Obligatorio si obtuviste menos de lo planeado.",
    )

    def __init__(self, *args, planned, **kwargs):
        super().__init__(*args, **kwargs)
        self.planned = planned
        for item, amount in planned.items():
            self.fields[f"input_{item.pk}"] = forms.DecimalField(
                label=item.name, initial=amount, min_value=0, **QUANTITY
            )

    def input_rows(self):
        return [
            {"item": item, "planned": amount, "field": self[f"input_{item.pk}"],
             "short": amount > item.balance.available}
            for item, amount in self.planned.items()
        ]

    def inputs(self):
        return {item: self.cleaned_data[f"input_{item.pk}"] for item in self.planned}
