from django.db.models import Count, Q
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.core.mixins import FormPageMixin

from .forms import CustomerForm
from .models import Customer


class CustomerList(ListView):
    template_name = "customers/customer_list.html"
    paginate_by = 50

    def get_queryset(self):
        customers = Customer.objects.annotate(order_count=Count("orders")).order_by("name")
        if q := self.request.GET.get("q", "").strip():
            customers = customers.filter(Q(name__icontains=q) | Q(phone__icontains=q))
        return customers


class CustomerDetail(DetailView):
    model = Customer
    template_name = "customers/customer_detail.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(orders=self.object.orders.with_paid(), **kwargs)


class CustomerCreate(FormPageMixin, CreateView):
    model = Customer
    form_class = CustomerForm
    page_title = "Nuevo cliente"
    submit_label = "Crear cliente"
    success_message = "Cliente creado."


class CustomerEdit(FormPageMixin, UpdateView):
    model = Customer
    form_class = CustomerForm
    page_title = "Editar cliente"
