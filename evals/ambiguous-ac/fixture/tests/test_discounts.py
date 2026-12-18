import unittest

from shop.discounts import CODES


class CodesTableTest(unittest.TestCase):
    def test_table_has_the_marketing_codes(self):
        self.assertEqual(set(CODES), {"SAVE10", "WELCOME20", "SUMMER25", "MEGA120"})


if __name__ == "__main__":
    unittest.main()
