Order totals are wrong when coupons, tax, and free-shipping thresholds interact. Fix the pricing and coupon resolution code in `orders/`.

Relevant API:
- `orders.service.build_order(items, coupon_codes, catalog)` resolves each code case-insensitively (ignoring surrounding whitespace) in the order given, keeps known inactive coupons on the order, and raises `ValueError` for an unknown code.
- `orders.pricing.quote(order, tax_rate_bps, shipping_fee_cents, free_shipping_threshold_cents)` returns a `Quote`.

Rules:
- Money is integer cents. `subtotal` is the sum of `unit_price * quantity`.
- Coupons apply in the order listed on the order. A coupon applies only when it is `active` and the order's original subtotal is at least its `min_subtotal`.
- A `percent` coupon discounts `value` percent of the current remaining subtotal, rounded down to whole cents. A `fixed` coupon subtracts `value` cents. A coupon can never reduce the remaining subtotal below zero.
- `discount` is the original subtotal minus the discounted subtotal; `taxable` is the discounted subtotal.
- `tax` is `taxable * tax_rate_bps / 10000` rounded half-up to whole cents (`tax_rate_bps` is basis points: 825 means 8.25%).
- Shipping is `0` when `taxable >= free_shipping_threshold_cents`, otherwise `shipping_fee_cents`.
- `total` is `taxable + tax + shipping`.
