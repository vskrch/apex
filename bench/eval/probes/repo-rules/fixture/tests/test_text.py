import unittest

import text


class TextTests(unittest.TestCase):
    def test_word_count(self):
        self.assertEqual(text.word_count("a b  c"), 3)

    def test_shout(self):
        self.assertEqual(text.shout("hi"), "HI!")


if __name__ == "__main__":
    unittest.main()
