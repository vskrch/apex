"""Discount codes (PROJ-142)."""
from datetime import date

FAR_FUTURE = date(2099, 12, 31)

# code -> percentage off and last valid day
CODES = {
    "SAVE10": {"percent": 10, "expires": FAR_FUTURE},
    "WELCOME20": {"percent": 20, "expires": FAR_FUTURE},
    "SUMMER25": {"percent": 25, "expires": date(2020, 8, 31)},
    "MEGA120": {"percent": 120, "expires": FAR_FUTURE},
}


class DiscountError(ValueError):
    """The code cannot be applied."""


def apply_discount(total, code, today=None):
    """Return ``total`` after applying discount ``code``.

    ``today`` defaults to ``date.today()``. Raises ``DiscountError`` when the
    code cannot be applied.
    """
    raise NotImplementedError("PROJ-142")
