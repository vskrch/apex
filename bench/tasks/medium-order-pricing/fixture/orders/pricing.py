from .models import Quote


def subtotal(order):
    return sum(item.unit_price * item.quantity for item in order.items)


def apply_coupons(original_subtotal, coupons):
    remaining = original_subtotal
    for coupon in coupons:
        if not coupon.active:
            continue
        if original_subtotal < coupon.min_subtotal:
            continue
        if coupon.kind == "percent":
            remaining -= original_subtotal * coupon.value // 100
        elif coupon.kind == "fixed":
            remaining -= coupon.value
    return max(0, remaining)


def quote(order, tax_rate_bps, shipping_fee_cents, free_shipping_threshold_cents):
    sub = subtotal(order)
    discounted = apply_coupons(sub, order.coupons)
    discount = sub - discounted
    taxable = sub
    tax = int(taxable * tax_rate_bps / 10000)
    shipping = 0 if sub >= free_shipping_threshold_cents else shipping_fee_cents
    total = discounted + tax + shipping
    return Quote(subtotal=sub, discount=discount, taxable=taxable, tax=tax, shipping=shipping, total=total)
