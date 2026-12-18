import unittest

from text.slug import slugify


class SlugifyTest(unittest.TestCase):
    def test_single_spaces_become_dashes(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_lowercases(self):
        self.assertEqual(slugify("PYTHON"), "python")

    def test_repeated_spaces_do_not_crash(self):
        slugify("Hello  World")
        self.assertTrue(True)


if __name__ == "__main__":
    unittest.main()
