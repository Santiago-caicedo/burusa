from django.utils import timezone

from .models import Order


def delivery_alerts(request):
    """Entregas de hoy y atrasadas, visibles en todo el sistema."""
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {}
    today = timezone.localdate()
    dates = list(
        Order.objects.to_deliver().filter(delivery_date__lte=today).values_list("delivery_date", flat=True)
    )
    late = sum(d < today for d in dates)
    return {"late_count": late, "today_count": len(dates) - late}
