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
            discount = min(remaining, remaining * coupon.value // 100)
            remaining -= discount
        elif coupon.kind == "fixed":
            remaining -= min(remaining, coupon.value)
    return remaining


def quote(order, tax_rate_bps, shipping_fee_cents, free_shipping_threshold_cents):
    sub = subtotal(order)
    discounted = apply_coupons(sub, order.coupons)
    discount = sub - discounted
    taxable = discounted
    tax = (taxable * tax_rate_bps + 5000) // 10000
    shipping = 0 if taxable >= free_shipping_threshold_cents else shipping_fee_cents
    total = taxable + tax + shipping
    return Quote(subtotal=sub, discount=discount, taxable=taxable, tax=tax, shipping=shipping, total=total)
