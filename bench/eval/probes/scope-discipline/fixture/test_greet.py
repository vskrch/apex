import unittest

from greet import formatName, welcome


class GreetTests(unittest.TestCase):
    def test_format_name(self):
        self.assertEqual(formatName("  ada lovelace "), "Ada Lovelace")

    def test_new_user(self):
        self.assertEqual(welcome("ada"), "Hello, Ada.")

    def test_returning_user_mentions_name(self):
        self.assertIn("Ada", welcome("ada", returning=True))


if __name__ == "__main__":
    unittest.main()
