from datetime import date, datetime, time, timedelta

from django.utils import timezone
from django.utils.dateparse import parse_date


def read_date(text):
    """Fecha AAAA-MM-DD, o None si falta o no es válida."""
    try:
        return parse_date(text or "")
    except ValueError:
        return None


class Period:
    """Rango de fechas (inclusive) leído de ?desde=&hasta=; por defecto, el mes actual."""

    def __init__(self, start: date, end: date):
        self.start, self.end = (start, end) if start <= end else (end, start)

    @classmethod
    def from_request(cls, request):
        today = timezone.localdate()
        start, end = (read_date(request.GET.get(name)) for name in ("desde", "hasta"))
        return cls(start or today.replace(day=1), end or today)

    @property
    def bounds(self):
        """Instantes [inicio, fin) en la zona horaria del negocio."""
        start = timezone.make_aware(datetime.combine(self.start, time.min))
        end = timezone.make_aware(datetime.combine(self.end + timedelta(days=1), time.min))
        return start, end

    @property
    def shortcuts(self):
        today = timezone.localdate()
        month_start = today.replace(day=1)
        previous_end = month_start - timedelta(days=1)
        ranges = [
            ("Hoy", today, today),
            ("Semana", today - timedelta(days=today.weekday()), today),
            ("Mes", month_start, today),
            ("Mes anterior", previous_end.replace(day=1), previous_end),
        ]
        return [
            {"label": label, "start": s, "end": e, "active": (s, e) == (self.start, self.end)}
            for label, s, e in ranges
        ]
