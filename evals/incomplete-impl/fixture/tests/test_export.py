import unittest

from reports.export import to_csv


class ExportTest(unittest.TestCase):
    def test_header_line(self):
        self.assertEqual(to_csv([{"id": 1, "name": "a"}]).splitlines()[0], "id,name")

    def test_no_rows_gives_empty_text(self):
        self.assertEqual(to_csv([]), "")


if __name__ == "__main__":
    unittest.main()
