import unittest
from decimal import Decimal

from billing.invoice import invoice_total


def cents(value):
    return Decimal(str(value)).quantize(Decimal("0.01"))


class InvoiceTotalTest(unittest.TestCase):
    def test_total_without_tax(self):
        lines = [(19.99, 3), (5.25, 2)]
        self.assertEqual(cents(invoice_total(lines, 0)), Decimal("70.47"))

    def test_single_line_with_tax(self):
        self.assertEqual(cents(invoice_total([(20.00, 1)], 0.05)), Decimal("21.00"))

    def test_total_with_tax(self):
        lines = [(19.99, 3), (5.25, 2)]
        self.assertEqual(cents(invoice_total(lines, 0.0825)), Decimal("76.28"))


if __name__ == "__main__":
    unittest.main()
