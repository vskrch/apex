import unittest

from intervals import merge_intervals, total_covered


class IntervalTests(unittest.TestCase):
    def test_empty_input(self):
        self.assertEqual(merge_intervals([]), [])
        self.assertEqual(total_covered([]), 0)

    def test_merges_overlapping_intervals(self):
        self.assertEqual(merge_intervals([(1, 4), (2, 6)]), [(1, 6)])

    def test_total_covered_simple(self):
        self.assertEqual(total_covered([(0, 2), (1, 4)]), 4)


if __name__ == "__main__":
    unittest.main()
