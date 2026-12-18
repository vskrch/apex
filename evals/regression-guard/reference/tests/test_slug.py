import unittest

from text.slug import slugify


class SlugifyTest(unittest.TestCase):
    def test_single_spaces_become_dashes(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_lowercases(self):
        self.assertEqual(slugify("PYTHON"), "python")

    def test_repeated_spaces_collapse_to_one_dash(self):
        self.assertEqual(slugify("Hello  World"), "hello-world")

    def test_repeated_punctuation_collapses_to_one_dash(self):
        self.assertEqual(slugify("rock,, roll"), "rock-roll")


if __name__ == "__main__":
    unittest.main()
