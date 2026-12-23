from django.views.generic import TemplateView

from apps.core.periods import Period
from apps.finance.services import period_summary
from apps.inventory.models import Item
from apps.orders.models import Order
from apps.recipes.models import Flavor

from . import services


class Home(TemplateView):
    template_name = "dashboard/home.html"

    def get_context_data(self, **kwargs):
        period = Period.from_request(self.request)
        upcoming = Order.objects.to_deliver().with_paid().select_related("customer")
        return super().get_context_data(
            period=period, summary=period_summary(period), sales=services.daily_sales(period),
            top=services.top_flavors(period), payments=services.collected_by_method(period),
            upcoming=upcoming.prefetch_related("lines__flavor").order_by("delivery_date", "delivery_time")[:6],
            pending_count=upcoming.count(), low_stock=Item.objects.low_stock().select_related("balance")[:8],
            **kwargs,
        )


class Capacity(TemplateView):
    template_name = "dashboard/capacity.html"

    def get_context_data(self, **kwargs):
        flavors = list(Flavor.objects.filter(is_active=True).select_related("item__balance"))
        rows, quantities = [], {}
        for flavor in flavors:
            text = self.request.GET.get(f"q{flavor.pk}", "")
            wanted = min(int(text), 100_000) if text.isdecimal() else 0
            if wanted:
                quantities[flavor] = wanted
            rows.append({**services.capacity(flavor), "wanted": wanted or ""})
        needs, without_recipe = services.needs_for(quantities)
        return super().get_context_data(
            rows=rows, needs=needs, without_recipe=without_recipe, total=sum(quantities.values()), **kwargs
        )
