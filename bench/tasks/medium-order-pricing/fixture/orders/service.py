from .models import Order


def find_coupon(catalog, code):
    for coupon in catalog:
        if coupon.code == code:
            return coupon
    return None


def build_order(items, coupon_codes, catalog):
    coupons = []
    for code in coupon_codes:
        coupon = find_coupon(catalog, code)
        if coupon is not None:
            coupons.append(coupon)
    return Order(items=list(items), coupons=coupons)
