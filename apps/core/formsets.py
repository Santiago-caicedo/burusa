from django.forms import BaseInlineFormSet, ValidationError


class LinesFormSet(BaseInlineFormSet):
    """Líneas de un documento: mínimo una y sin artículos repetidos."""

    unique_field = "item"
    empty_message = "Agrega al menos una línea."

    def clean(self):
        super().clean()
        if any(self.errors):
            return
        seen = set()
        for row in self.rows():
            value = row[self.unique_field]
            if value in seen:
                raise ValidationError(f"“{value}” está repetido; déjalo en una sola línea.")
            seen.add(value)
        if not seen:
            raise ValidationError(self.empty_message)

    def rows(self):
        return [
            f.cleaned_data
            for f in self.forms
            if f.cleaned_data and not f.cleaned_data.get("DELETE") and f.cleaned_data.get(self.unique_field)
        ]
