from dataclasses import dataclass, field
from typing import List


@dataclass(frozen=True)
class LineItem:
    sku: str
    unit_price: int
    quantity: int = 1


@dataclass(frozen=True)
class Coupon:
    code: str
    kind: str
    value: int
    min_subtotal: int = 0
    active: bool = True


@dataclass
class Order:
    items: List[LineItem] = field(default_factory=list)
    coupons: List[Coupon] = field(default_factory=list)


@dataclass(frozen=True)
class Quote:
    subtotal: int
    discount: int
    taxable: int
    tax: int
    shipping: int
    total: int
