import unittest

from text.slug import slugify


class SlugifyTest(unittest.TestCase):
    def test_single_spaces_become_dashes(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_lowercases(self):
        self.assertEqual(slugify("PYTHON"), "python")


if __name__ == "__main__":
    unittest.main()
