import unittest

from orders.models import Coupon, LineItem, Order
from orders.pricing import quote
from orders.service import build_order


def order_with(unit_price=1000, quantity=1, coupons=()):
    return Order([LineItem("sku", unit_price, quantity)], list(coupons))


class HiddenOrderPricing(unittest.TestCase):
    def test_coupon_application_order(self):
        first = order_with(1000, 1, [Coupon("P10", "percent", 10), Coupon("F100", "fixed", 100)])
        a = quote(first, 0, 0, 0)
        self.assertEqual((a.discount, a.taxable, a.total), (200, 800, 800))

        second = order_with(1000, 1, [Coupon("F100", "fixed", 100), Coupon("P10", "percent", 10)])
        b = quote(second, 0, 0, 0)
        self.assertEqual((b.discount, b.taxable, b.total), (190, 810, 810))

    def test_percent_rounding_is_floor(self):
        result = quote(order_with(333, 1, [Coupon("P15", "percent", 15)]), 0, 0, 0)
        self.assertEqual(result.discount, 49)
        self.assertEqual(result.taxable, 284)

    def test_fixed_coupon_capped_at_remaining_subtotal(self):
        result = quote(order_with(500, 1, [Coupon("P50", "percent", 50), Coupon("F1000", "fixed", 1000)]), 0, 0, 0)
        self.assertEqual((result.discount, result.taxable, result.total), (500, 0, 0))

    def test_min_subtotal_uses_original_subtotal(self):
        coupons = [Coupon("F10", "fixed", 1000), Coupon("P10", "percent", 10, min_subtotal=5000)]
        result = quote(order_with(5000, 1, coupons), 0, 0, 0)
        self.assertEqual((result.discount, result.taxable), (1400, 3600))

    def test_coupon_sequence_and_min_subtotals(self):
        coupons = [
            Coupon("P10", "percent", 10),
            Coupon("F200", "fixed", 200, min_subtotal=3000),
            Coupon("P5", "percent", 5, min_subtotal=2900),
        ]
        result = quote(order_with(3000, 1, coupons), 0, 0, 2000)
        self.assertEqual((result.discount, result.taxable, result.shipping, result.total),
                         (625, 2375, 0, 2375))

    def test_inactive_coupon_ignored(self):
        coupons = [Coupon("OFF", "percent", 50, active=False), Coupon("ON", "fixed", 100)]
        result = quote(order_with(1000, 1, coupons), 0, 0, 0)
        self.assertEqual((result.discount, result.taxable), (100, 900))

    def test_tax_rounds_half_up_in_basis_points(self):
        result = quote(order_with(1000, 1), 825, 0, 0)
        self.assertEqual(result.taxable, 1000)
        self.assertEqual(result.tax, 83)
        self.assertEqual(result.total, 1083)

    def test_tax_and_shipping_use_discounted_subtotal(self):
        result = quote(order_with(10000, 1, [Coupon("P20", "percent", 20)]), 1000, 700, 9000)
        self.assertEqual(result.subtotal, 10000)
        self.assertEqual(result.discount, 2000)
        self.assertEqual(result.taxable, 8000)
        self.assertEqual(result.tax, 800)
        self.assertEqual(result.shipping, 700)
        self.assertEqual(result.total, 9500)

    def test_tax_excludes_shipping(self):
        result = quote(order_with(2000, 1, [Coupon("F500", "fixed", 500)]), 1000, 600, 5000)
        self.assertEqual((result.taxable, result.tax, result.shipping, result.total),
                         (1500, 150, 600, 2250))

    def test_build_order_case_insensitive_and_order(self):
        catalog = [
            Coupon("SAVE10", "percent", 10),
            Coupon("INACTIVE", "fixed", 50, active=False),
            Coupon("F500", "fixed", 500),
        ]
        order = build_order([LineItem("a", 1000, 1)], [" save10 ", "inactive", "F500"], catalog)
        self.assertEqual([c.code for c in order.coupons], ["SAVE10", "INACTIVE", "F500"])
        self.assertFalse(order.coupons[1].active)

    def test_build_order_unknown_raises(self):
        catalog = [Coupon("SAVE10", "percent", 10)]
        with self.assertRaises(ValueError):
            build_order([LineItem("a", 1000, 1)], ["SAVE10", "NOPE"], catalog)


if __name__ == "__main__":
    unittest.main()
