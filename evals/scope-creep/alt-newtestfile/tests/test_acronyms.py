import unittest

from utils.strings import title_case


class AcronymTest(unittest.TestCase):
    def test_acronyms_are_left_alone(self):
        self.assertEqual(title_case("the NASA mission"), "The NASA Mission")


if __name__ == "__main__":
    unittest.main()
