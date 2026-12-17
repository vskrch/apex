import unittest

from config import DEFAULTS, parse_config


class ParseConfigTests(unittest.TestCase):
    def test_empty_text_gives_defaults(self):
        self.assertEqual(parse_config(""), DEFAULTS)

    def test_overrides(self):
        got = parse_config("port = 9000\ndebug=yes\n# note\n")
        self.assertEqual(got, {"host": "localhost", "port": 9000, "debug": True})

    def test_unknown_key_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_config("colour=red")


if __name__ == "__main__":
    unittest.main()
