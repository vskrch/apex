import unittest

from sizeof import format_size, parse_size


class SizeTests(unittest.TestCase):
    def test_format_size(self):
        self.assertEqual(format_size(0), "0 B")
        self.assertEqual(format_size(1024), "1.00 KiB")

    def test_parse_plain_and_binary(self):
        self.assertEqual(parse_size("0"), 0)
        self.assertEqual(parse_size("2 KiB"), 2048)

    def test_parse_decimal(self):
        self.assertEqual(parse_size("1.5 KB"), 1500)


if __name__ == "__main__":
    unittest.main()
