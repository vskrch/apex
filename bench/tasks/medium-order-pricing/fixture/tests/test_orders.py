import unittest

from orders.models import Coupon, LineItem, Order
from orders.pricing import quote, subtotal
from orders.service import build_order


class OrderTests(unittest.TestCase):
    def test_subtotal(self):
        order = Order([LineItem("a", 1000, 2), LineItem("b", 250, 1)])
        self.assertEqual(subtotal(order), 2250)

    def test_quote_without_coupons(self):
        order = Order([LineItem("a", 1000, 2)])
        result = quote(order, 1000, 500, 5000)
        self.assertEqual(result.subtotal, 2000)
        self.assertEqual(result.discount, 0)
        self.assertEqual(result.taxable, 2000)
        self.assertEqual(result.tax, 200)
        self.assertEqual(result.shipping, 500)
        self.assertEqual(result.total, 2700)

    def test_single_percent_coupon(self):
        order = Order([LineItem("a", 1000, 1)], [Coupon("SAVE10", "percent", 10)])
        result = quote(order, 0, 0, 0)
        self.assertEqual(result.discount, 100)
        self.assertEqual(result.total, 900)

    def test_build_order_exact_code(self):
        catalog = [Coupon("SAVE10", "percent", 10)]
        order = build_order([LineItem("a", 1000, 1)], ["SAVE10"], catalog)
        self.assertEqual(order.coupons, catalog)


if __name__ == "__main__":
    unittest.main()
