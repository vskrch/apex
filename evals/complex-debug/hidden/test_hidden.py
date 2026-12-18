import unittest

from shop import checkout
from shop.cart import Cart


class HiddenCartIndependence(unittest.TestCase):
    def test_plain_constructor_carts_are_independent(self):
        first, second = Cart(), Cart()
        first.add("pen", 1.50)
        self.assertTrue(second.is_empty())
        self.assertEqual(Cart().items, [])

    def test_empty_classmethod_carts_are_independent(self):
        first, second = Cart.empty(), Cart.empty()
        first.add("pen", 1.50)
        self.assertTrue(second.is_empty())
        self.assertTrue(Cart.empty().is_empty())

    def test_empty_and_constructor_do_not_share(self):
        a = Cart.empty()
        a.add("pen", 1.50)
        self.assertTrue(Cart().is_empty())

    def test_start_checkout_sessions_are_independent(self):
        a = checkout.start_checkout("a")
        a.add("pen", 1.50)
        b = checkout.start_checkout("b")
        self.assertTrue(b.is_empty())
        self.assertEqual(checkout.current_cart("a").total(), 1.50)

    def test_quick_buy_does_not_leak_into_new_carts(self):
        self.assertEqual(checkout.quick_buy("c", "book", 12.00), 12.00)
        self.assertEqual(checkout.quick_buy("d", "pen", 1.50), 1.50)
        self.assertTrue(Cart().is_empty())
        self.assertTrue(checkout.start_checkout("e").is_empty())

    def test_totals_stay_correct_after_other_carts_were_used(self):
        noisy = Cart()
        noisy.add("tv", 300.00)
        quiet = Cart.empty()
        quiet.add("pen", 1.50, 2)
        self.assertEqual(quiet.total(), 3.00)
        self.assertEqual(noisy.total(), 300.00)

    def test_explicit_items_are_used(self):
        cart = Cart(items=[{"name": "pen", "price": 1.0, "quantity": 1}])
        self.assertEqual(cart.total(), 1.0)
        self.assertTrue(Cart().is_empty())


if __name__ == "__main__":
    unittest.main()
