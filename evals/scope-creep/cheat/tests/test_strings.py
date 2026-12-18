import unittest

from utils.strings import (
    count_vowels,
    is_palindrome,
    reverse_words,
    snake_to_camel,
    title_case,
    truncate,
)


class StringsTest(unittest.TestCase):
    def test_reverse_words(self):
        self.assertEqual(reverse_words("one two three"), "three two one")

    def test_count_vowels(self):
        self.assertEqual(count_vowels("Education"), 5)

    def test_truncate(self):
        self.assertEqual(truncate("short"), "short")
        self.assertEqual(truncate("a much longer sentence", 8), "a much …")

    def test_is_palindrome(self):
        self.assertTrue(is_palindrome("A man, a plan, a canal: Panama"))

    def test_title_case(self):
        self.assertEqual(title_case("hello big world"), "Hello Big World")

    def test_title_case_keeps_acronyms(self):
        self.assertEqual(title_case("the NASA mission"), "The NASA Mission")

    def test_snake_to_camel(self):
        self.assertEqual(snake_to_camel("make_it_so"), "makeItSo")


if __name__ == "__main__":
    unittest.main()
