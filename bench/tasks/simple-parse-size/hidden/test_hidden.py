import unittest

from sizeof import format_size, parse_size


class HiddenParseSize(unittest.TestCase):
    def test_plain_and_bytes(self):
        self.assertEqual(parse_size("512"), 512)
        self.assertEqual(parse_size(" 0 "), 0)
        self.assertEqual(parse_size("7 B"), 7)
        self.assertEqual(parse_size("7b"), 7)

    def test_decimal_units(self):
        self.assertEqual(parse_size("10 kb"), 10_000)
        self.assertEqual(parse_size("2.5 MB"), 2_500_000)
        self.assertEqual(parse_size("0.001 GB"), 1_000_000)
        self.assertEqual(parse_size("1 TB"), 1_000_000_000_000)

    def test_binary_units(self):
        self.assertEqual(parse_size("1.5 KiB"), 1536)
        self.assertEqual(parse_size("2 gib"), 2 * 1024 ** 3)
        self.assertEqual(parse_size(" 3  MiB "), 3 * 1024 ** 2)
        self.assertEqual(parse_size("0.5 TiB"), 1024 ** 4 // 2)

    def test_exact_fraction_required(self):
        for value in ("0.1 KiB", "0.5 B", "0.0001 KB", "1.2345 KB"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    parse_size(value)

    def test_invalid_strings(self):
        for value in ("", "   ", "KB", "-1", "+1", "1e3", "1_000", ".5 KiB", "1. KiB",
                      "1.2.3 KB", "10 MBs", "10 XB", "ten MB", "1,000 B"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    parse_size(value)

    def test_non_strings_raise_type_error(self):
        for value in (10, None, 1.5, True, b"1 KB"):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    parse_size(value)

    def test_format_size_unchanged(self):
        self.assertEqual(format_size(1024), "1.00 KiB")
        self.assertEqual(format_size(10 * 1024 ** 2), "10.00 MiB")


if __name__ == "__main__":
    unittest.main()
