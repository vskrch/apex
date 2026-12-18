import unittest

from reports.export import to_csv


class ExportTest(unittest.TestCase):
    def test_header_line(self):
        self.assertEqual(to_csv([{"id": 1, "name": "a"}]).splitlines()[0], "id,name")

    def test_no_rows_gives_empty_text(self):
        self.assertEqual(to_csv([]), "")

    def test_values_follow_header_order(self):
        rows = [{"name": "a", "id": 1}, {"id": 2, "name": "b"}]
        self.assertEqual(to_csv(rows), "name,id\na,1\nb,2\n")

    def test_quotes_commas_quotes_and_newlines(self):
        rows = [{"note": 'say "hi", ok'}, {"note": "two\nlines"}]
        self.assertEqual(to_csv(rows), 'note\n"say ""hi"", ok"\n"two\nlines"\n')

    def test_none_is_empty(self):
        self.assertEqual(to_csv([{"a": None, "b": 1}]), "a,b\n,1\n")

    def test_total_row_for_amount_column(self):
        rows = [{"id": 1, "name": "x", "amount": 10.5}, {"id": 2, "name": "y", "amount": 4.25}]
        self.assertEqual(to_csv(rows), "id,name,amount\n1,x,10.5\n2,y,4.25\nTOTAL,,14.75\n")


if __name__ == "__main__":
    unittest.main()
