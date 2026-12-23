from django import forms
from django.db import transaction
from django.utils.text import slugify

from apps.core.formsets import LinesFormSet
from apps.inventory.models import Item

from .models import Flavor, RecipeLine, RecipeVersion


class FlavorForm(forms.ModelForm):
    class Meta:
        model = Flavor
        fields = ["name", "price", "description", "photo", "is_active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    @transaction.atomic
    def save(self, commit=True):
        flavor = self.instance
        if not flavor.pk:
            flavor.item = Item.objects.create(
                sku=self._free_sku(flavor.name), name=f"Galleta {flavor.name}",
                kind=Item.Kind.FINISHED, unit=Item.Unit.UNIT,
            )
        elif "name" in self.changed_data:
            flavor.item.name = f"Galleta {flavor.name}"
            flavor.item.save()
        return super().save(commit)

    @staticmethod
    def _free_sku(name):
        base = f"GAL-{slugify(name).upper()}"[:34]
        sku, n = base, 2
        while Item.objects.filter(sku=sku).exists():
            sku, n = f"{base}-{n}", n + 1
        return sku


class RecipeForm(forms.ModelForm):
    class Meta:
        model = RecipeVersion
        fields = ["yield_quantity", "notes"]
        help_texts = {"yield_quantity": "Cuánto produce esta receta, en la unidad del producto."}


class RecipeLineForm(forms.ModelForm):
    class Meta:
        model = RecipeLine
        fields = ["item", "quantity", "role"]

    def __init__(self, *args, output, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["item"].queryset = (
            Item.objects.active().exclude(pk=output.pk).exclude(kind=Item.Kind.FINISHED)
        )


RecipeLineFormSet = forms.inlineformset_factory(
    RecipeVersion, RecipeLine, form=RecipeLineForm, formset=LinesFormSet, extra=0, min_num=1
)


def recipe_line_formset(output, data=None, initial=None):
    """Formset sin instancia: cada guardado crea una versión nueva."""
    formset = RecipeLineFormSet(
        data, queryset=RecipeLine.objects.none(), initial=initial, prefix="lines", form_kwargs={"output": output}
    )
    formset.extra = max(len(initial or []) - 1, 0)
    return formset
