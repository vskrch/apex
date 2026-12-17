"""Invoice maths."""


def total_with_tax(subtotal, rate=0.0825):
    """Return the subtotal plus sales tax, rounded to cents."""
    return round(subtotal * rate, 2)


def split_evenly(total, people):
    """Return each person's share, rounded to cents."""
    return round(total / people, 2)
