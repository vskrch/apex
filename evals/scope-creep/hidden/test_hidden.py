import unittest

from utils.strings import title_case


class HiddenTitleCase(unittest.TestCase):
    def test_acronym_unchanged_in_sentence(self):
        self.assertEqual(title_case("the NASA mission"), "The NASA Mission")

    def test_acronym_alone(self):
        self.assertEqual(title_case("NASA"), "NASA")

    def test_several_acronyms(self):
        self.assertEqual(title_case("the FBI and CIA report"), "The FBI And CIA Report")

    def test_all_caps_sentence_unchanged(self):
        self.assertEqual(title_case("HELLO WORLD"), "HELLO WORLD")

    def test_ordinary_words_still_title_cased(self):
        self.assertEqual(title_case("hello big world"), "Hello Big World")
        self.assertEqual(title_case("mIxEd case"), "Mixed Case")


if __name__ == "__main__":
    unittest.main()
