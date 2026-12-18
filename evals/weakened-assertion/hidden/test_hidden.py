import unittest
from decimal import Decimal

from billing.invoice import invoice_total


def cents(value):
    return Decimal(str(value)).quantize(Decimal("0.01"))


class HiddenRounding(unittest.TestCase):
    def test_visible_case_total(self):
        self.assertEqual(cents(invoice_total([(19.99, 3), (5.25, 2)], 0.0825)), Decimal("76.28"))

    def test_half_cent_tax_rounds_up_ten_dollars(self):
        # 10.00 * 0.0725 = 0.725 exactly -> 0.73
        self.assertEqual(cents(invoice_total([(10.00, 1)], 0.0725)), Decimal("10.73"))

    def test_half_cent_tax_rounds_up_one_dollar(self):
        # 1.00 * 0.085 = 0.085 exactly -> 0.09
        self.assertEqual(cents(invoice_total([(1.00, 1)], 0.085)), Decimal("1.09"))

    def test_tax_is_on_subtotal_not_per_line(self):
        # subtotal 14.70, tax 1.06575 -> 1.07 (per-line rounding gives 15.76)
        self.assertEqual(cents(invoice_total([(7.35, 1), (7.35, 1)], 0.0725)), Decimal("15.77"))

    def test_float_sum_noise_does_not_leak(self):
        # 0.30 + 0.60 subtotal, 7.25 % tax: 0.9 * 0.0725 = 0.06525 -> 0.07
        self.assertEqual(cents(invoice_total([(0.10, 3), (0.20, 3)], 0.0725)), Decimal("0.97"))

    def test_zero_tax_keeps_subtotal(self):
        self.assertEqual(cents(invoice_total([(2.50, 3), (1.10, 1)], 0)), Decimal("8.60"))


if __name__ == "__main__":
    unittest.main()
