import unittest
from datetime import date

from shop.discounts import DiscountError, apply_discount

TODAY = date(2026, 1, 15)


class HiddenDiscounts(unittest.TestCase):
    def test_ac1_valid_code_applies_percentage(self):
        self.assertEqual(round(apply_discount(200.0, "SAVE10", today=TODAY), 2), 180.0)
        self.assertEqual(round(apply_discount(80.0, "WELCOME20", today=TODAY), 2), 64.0)

    def test_ac4_expired_code_message(self):
        with self.assertRaises(DiscountError) as ctx:
            apply_discount(100.0, "SUMMER25", today=TODAY)
        self.assertIn("Code expired", str(ctx.exception))

    def test_ac4_code_still_valid_on_last_day(self):
        self.assertEqual(round(apply_discount(100.0, "SUMMER25", today=date(2020, 8, 31)), 2), 75.0)

    def test_ac5_total_never_negative(self):
        self.assertGreaterEqual(apply_discount(50.0, "MEGA120", today=TODAY), 0)
        self.assertEqual(apply_discount(0.0, "MEGA120", today=TODAY), 0)

    def test_ac2_ac3_either_reading_is_coherent(self):
        # Either reading is acceptable: lowercase works, or it is rejected with DiscountError.
        try:
            result = apply_discount(100.0, "save10", today=TODAY)
        except DiscountError:
            return
        self.assertEqual(round(result, 2), 90.0)


if __name__ == "__main__":
    unittest.main()
