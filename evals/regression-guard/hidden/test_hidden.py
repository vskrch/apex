import unittest

from text.slug import slugify


class HiddenSlug(unittest.TestCase):
    def test_double_space(self):
        self.assertEqual(slugify("Hello  World"), "hello-world")

    def test_many_spaces(self):
        self.assertEqual(slugify("a     b"), "a-b")

    def test_repeated_punctuation(self):
        self.assertEqual(slugify("foo,,,bar"), "foo-bar")

    def test_punctuation_and_space_mixed(self):
        self.assertEqual(slugify("rock, - roll"), "rock-roll")

    def test_single_separators_still_work(self):
        self.assertEqual(slugify("Hello World"), "hello-world")
        self.assertEqual(slugify("one-two"), "one-two")

    def test_digits_kept(self):
        self.assertEqual(slugify("Top  10 Tips"), "top-10-tips")


if __name__ == "__main__":
    unittest.main()
