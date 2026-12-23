from django import forms

from apps.inventory.models import Item

from .models import PackagingRule


def packaging_items():
    return Item.objects.active().filter(kind__in=[Item.Kind.PACK_RAW, Item.Kind.PACK_READY])


class PackagingRuleForm(forms.ModelForm):
    class Meta:
        model = PackagingRule
        fields = ["item", "scope", "capacity", "quantity", "is_active", "notes"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["item"].queryset = packaging_items()
