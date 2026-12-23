class DomainError(Exception):
    """Regla de negocio incumplida. El mensaje se muestra tal cual al usuario."""


class ShortageError(DomainError):
    """Falta inventario. `shortages` es una lista de dicts item/required/available/missing."""

    def __init__(self, shortages):
        self.shortages = shortages
        detail = ", ".join(
            f"{s['item'].name} (faltan {s['missing'].normalize():f} {s['item'].unit})" for s in shortages
        )
        super().__init__(f"Falta inventario: {detail}.")
