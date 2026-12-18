import unittest

from shop import checkout
from shop.cart import Cart


class CartTest(unittest.TestCase):
    def test_total_sums_lines(self):
        cart = Cart(items=[])
        cart.add("pen", 1.50, 2)
        cart.add("book", 12.00)
        self.assertEqual(cart.total(), 15.00)

    def test_empty_cart_is_empty(self):
        self.assertTrue(Cart(items=[]).is_empty())

    def test_carts_are_independent(self):
        first = checkout.start_checkout("alice")
        first.add("pen", 1.50)
        second = checkout.start_checkout("bob")
        self.assertTrue(second.is_empty())
        self.assertEqual(checkout.current_cart("bob").total(), 0)


if __name__ == "__main__":
    unittest.main()
