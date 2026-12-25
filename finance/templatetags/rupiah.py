from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


def _format(value):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    negative = number < 0
    number = abs(number)
    text = f"{number:,.0f}".replace(",", ".")
    return f"-{text}" if negative else text


@register.filter
def ribuan(value):
    """1234567 -> '1.234.567' (tanpa prefix)."""
    formatted = _format(value)
    return formatted if formatted is not None else value


@register.filter
def rupiah(value):
    """1234567 -> 'Rp 1.234.567'."""
    formatted = _format(value)
    return f"Rp {formatted}" if formatted is not None else value
