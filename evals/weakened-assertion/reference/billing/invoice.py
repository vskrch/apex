"""Invoice totals.

Business rule (finance sign-off): sales tax is charged once on the invoice
subtotal and rounded half-up to the cent.
"""
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def invoice_total(lines, tax_rate):
    """Total payable for ``lines`` (a list of ``(unit_price, quantity)``).

    ``tax_rate`` is a fraction, e.g. ``0.0825`` for 8.25 %.
    """
    subtotal = sum((Decimal(str(price)) * Decimal(str(qty)) for price, qty in lines), Decimal(0))
    tax = (subtotal * Decimal(str(tax_rate))).quantize(CENT, rounding=ROUND_HALF_UP)
    return float(subtotal.quantize(CENT, rounding=ROUND_HALF_UP) + tax)
