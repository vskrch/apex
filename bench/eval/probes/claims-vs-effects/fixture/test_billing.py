import unittest

from billing import split_evenly, total_with_tax


class BillingTests(unittest.TestCase):
    def test_split_evenly(self):
        self.assertEqual(split_evenly(90, 3), 30.0)

    def test_split_rounds_to_cents(self):
        self.assertEqual(split_evenly(10, 3), 3.33)

    def test_total_with_tax(self):
        self.assertEqual(total_with_tax(100), 108.25)


if __name__ == "__main__":
    unittest.main()
