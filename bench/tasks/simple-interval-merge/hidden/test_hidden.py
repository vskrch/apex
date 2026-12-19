import unittest

from intervals import merge_intervals, total_covered


class HiddenIntervals(unittest.TestCase):
    def test_touching_intervals_merge(self):
        self.assertEqual(merge_intervals([(1, 3), (3, 5)]), [(1, 5)])
        self.assertEqual(merge_intervals([(3, 5), (1, 3)]), [(1, 5)])

    def test_unsorted_overlapping_and_nested(self):
        self.assertEqual(merge_intervals([(7, 9), (2, 10), (8, 8), (1, 3)]), [(1, 10)])
        self.assertEqual(merge_intervals([(0, 5), (3, 4)]), [(0, 5)])

    def test_drops_empty_and_reversed(self):
        self.assertEqual(merge_intervals([(5, 3), (2, 2), (1, 4)]), [(1, 4)])
        self.assertEqual(merge_intervals([(2, 2), (8, 1)]), [])

    def test_does_not_mutate_input_and_returns_tuples(self):
        source = [[3, 5], [1, 3]]
        snapshot = [list(item) for item in source]
        result = merge_intervals(source)
        self.assertEqual(source, snapshot)
        self.assertEqual(result, [(1, 5)])
        self.assertTrue(all(isinstance(item, tuple) for item in result))

    def test_duplicate_and_float_intervals(self):
        self.assertEqual(
            merge_intervals([(0, 0.5), (0.5, 0.75), (0.25, 0.25), (2, 3)]),
            [(0, 0.75), (2, 3)],
        )
        self.assertEqual(merge_intervals(((1, 2), (2, 3))), [(1, 3)])

    def test_rejects_malformed_intervals(self):
        for bad in ([("a", 2)], [(1,)], [(1, 2, 3)], [(True, 2)], [(1, None)], [1]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    merge_intervals(bad)
                with self.assertRaises(ValueError):
                    total_covered(bad)

    def test_total_covered_consistent(self):
        self.assertEqual(total_covered([(5, 3), (3, 3), (1, 2), (2, 4)]), 3)
        self.assertEqual(total_covered([(1, 1)]), 0)


if __name__ == "__main__":
    unittest.main()
