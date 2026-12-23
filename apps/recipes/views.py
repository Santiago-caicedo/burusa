from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, DetailView, TemplateView, UpdateView

from apps.core.exceptions import DomainError
from apps.core.mixins import AdminRequiredMixin, FormPageMixin
from apps.inventory.models import Item

from . import services
from .forms import FlavorForm, RecipeForm, recipe_line_formset
from .models import Flavor


class FlavorList(TemplateView):
    template_name = "recipes/flavor_list.html"

    def get_context_data(self, **kwargs):
        flavors = Flavor.objects.select_related("item__balance").order_by("-is_active", "name")
        kinds = [Item.Kind.PREPARATION, Item.Kind.PACK_READY]
        preparations = (
            Item.objects.active()
            .filter(Q(kind__in=kinds) | Q(recipe_versions__is_current=True))
            .exclude(kind=Item.Kind.FINISHED)
            .select_related("balance").distinct()
        )
        return super().get_context_data(
            rows=[services.flavor_economics(f) for f in flavors],
            preparations=[
                {"item": p, "recipe": services.current_recipe(p), "cost": services.item_cost(p)}
                for p in preparations
            ],
            **kwargs,
        )


class FlavorCreate(AdminRequiredMixin, FormPageMixin, CreateView):
    model = Flavor
    form_class = FlavorForm
    page_title = "Nuevo sabor"
    submit_label = "Crear sabor"
    success_message = "Sabor creado. Ahora define su receta."


class FlavorEdit(AdminRequiredMixin, FormPageMixin, UpdateView):
    model = Flavor
    form_class = FlavorForm
    page_title = "Editar sabor"


class RecipeDetail(DetailView):
    """Ficha de receta de un sabor o de una preparación."""

    queryset = Item.objects.select_related("balance")
    context_object_name = "item"
    template_name = "recipes/recipe_detail.html"

    def get_context_data(self, **kwargs):
        flavor = Flavor.objects.filter(item=self.object).first()
        recipe = services.current_recipe(self.object)
        return super().get_context_data(
            flavor=flavor, recipe=recipe,
            costing=services.cost_recipe(recipe) if recipe else None,
            economics=services.flavor_economics(flavor) if flavor else None,
            versions=self.object.recipe_versions.select_related("created_by"),
            **kwargs,
        )


class RecipeEdit(AdminRequiredMixin, View):
    def dispatch(self, request, *args, **kwargs):
        self.output = get_object_or_404(Item, pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def render(self, form, formset):
        context = {
            "item": self.output, "form": form, "formset": formset,
            "back_url": reverse("recipes:detail", args=[self.output.pk]),
        }
        return render(self.request, "recipes/recipe_form.html", context)

    def get(self, request, pk):
        recipe = services.current_recipe(self.output)
        initial = list(recipe.lines.values("item", "quantity", "role")) if recipe else None
        form = RecipeForm(initial={"yield_quantity": recipe.yield_quantity if recipe else 1})
        return self.render(form, recipe_line_formset(self.output, initial=initial))

    def post(self, request, pk):
        form, formset = RecipeForm(request.POST), recipe_line_formset(self.output, request.POST)
        if not (form.is_valid() and formset.is_valid()):
            return self.render(form, formset)
        try:
            version = services.save_new_version(
                output=self.output, lines=formset.rows(), user=request.user, **form.cleaned_data
            )
        except DomainError as error:
            form.add_error(None, str(error))
            return self.render(form, formset)
        messages.success(request, f"Receta guardada como versión {version.number}.")
        return redirect("recipes:detail", self.output.pk)
