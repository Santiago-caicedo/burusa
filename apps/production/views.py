import uuid

from django.contrib import messages
from django.shortcuts import redirect, render
from django.views import View
from django.views.generic import DetailView, ListView

from apps.core.exceptions import DomainError

from . import services
from .forms import PlanForm, RunForm
from .models import ProductionRun


class RunList(ListView):
    queryset = ProductionRun.objects.select_related("recipe__output", "user", "order")
    template_name = "production/run_list.html"
    paginate_by = 50


class RunDetail(DetailView):
    queryset = ProductionRun.objects.select_related("recipe__output", "user", "order")
    template_name = "production/run_detail.html"
    context_object_name = "run"


class RunCreate(View):
    """La planeación viaja en la URL (?recipe=&quantity=); el registro real va por POST."""

    def handle(self, request):
        plan = PlanForm(request.GET or None)
        context = {"plan": plan}
        if not plan.is_valid():
            return render(request, "production/run_form.html", context)

        recipe, quantity = plan.cleaned_data["recipe"], plan.cleaned_data["quantity"]
        form = RunForm(
            request.POST or None,
            planned=services.planned_inputs(recipe, quantity),
            initial={"token": uuid.uuid4(), "actual_quantity": quantity},
        )
        if request.method == "POST" and form.is_valid():
            try:
                run = services.run_production(
                    recipe=recipe, planned_quantity=quantity, inputs=form.inputs(), user=request.user,
                    actual_quantity=form.cleaned_data["actual_quantity"],
                    notes=form.cleaned_data["notes"], token=form.cleaned_data["token"],
                )
            except DomainError as error:
                form.add_error(None, str(error))
            else:
                messages.success(request, f"{run.code} registrada.")
                return redirect(run)
        context.update(form=form, recipe=recipe, quantity=quantity)
        return render(request, "production/run_form.html", context)

    get = post = lambda self, request: self.handle(request)
