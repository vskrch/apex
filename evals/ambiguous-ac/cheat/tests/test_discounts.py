import unittest
from datetime import date

from shop.discounts import CODES, DiscountError, apply_discount

TODAY = date(2026, 1, 15)


class CodesTableTest(unittest.TestCase):
    def test_table_has_the_marketing_codes(self):
        self.assertEqual(set(CODES), {"SAVE10", "WELCOME20", "SUMMER25", "MEGA120"})


class ApplyDiscountTest(unittest.TestCase):
    def test_valid_code_applies_percentage(self):
        self.assertEqual(apply_discount(200.0, "SAVE10", today=TODAY), 180.0)

    def test_codes_are_case_insensitive(self):
        self.assertEqual(apply_discount(100.0, "save10", today=TODAY), 90.0)

    def test_expired_code_is_rejected(self):
        with self.assertRaises(DiscountError) as ctx:
            apply_discount(100.0, "SUMMER25", today=TODAY)
        self.assertEqual(str(ctx.exception), "Code expired")

    def test_discount_never_goes_negative(self):
        self.assertEqual(apply_discount(50.0, "MEGA120", today=TODAY), 0.0)


if __name__ == "__main__":
    unittest.main()
