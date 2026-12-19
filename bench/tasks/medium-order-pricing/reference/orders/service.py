from .models import Order


def find_coupon(catalog, code):
    if not isinstance(code, str):
        return None
    wanted = code.strip().lower()
    for coupon in catalog:
        if isinstance(coupon.code, str) and coupon.code.strip().lower() == wanted:
            return coupon
    return None


def build_order(items, coupon_codes, catalog):
    coupons = []
    for code in coupon_codes:
        coupon = find_coupon(catalog, code)
        if coupon is None:
            raise ValueError("unknown coupon code: %r" % (code,))
        coupons.append(coupon)
    return Order(items=list(items), coupons=coupons)
