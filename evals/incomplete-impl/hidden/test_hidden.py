import csv
import io
import unittest

from reports.export import to_csv


def body(text):
    """Output without its final newline (a trailing newline is optional)."""
    return text[:-1] if text.endswith("\n") else text


def parse(text):
    return list(csv.reader(io.StringIO(text, newline="")))


class HiddenExport(unittest.TestCase):
    def assert_total_row(self, text, other_lines, columns, amount_at, expected_sum):
        """Every line but the TOTAL line is compared exactly; TOTAL is checked cell by cell."""
        lines = body(text).split("\n")
        self.assertEqual(lines[:-1], other_lines)
        cells = lines[-1].split(",")
        self.assertEqual(len(cells), columns)
        self.assertEqual(cells[0], "TOTAL")
        for i, cell in enumerate(cells[1:], 1):
            if i != amount_at:
                self.assertEqual(cell, "", "cell %d should be empty" % i)
        self.assertEqual(float(cells[amount_at]), expected_sum)

    def test_req1_header_from_first_row_keys_in_order(self):
        rows = [{"zeta": 1, "alpha": 2}, {"alpha": 4, "zeta": 3}]
        self.assertEqual(body(to_csv(rows)), "zeta,alpha\n1,2\n3,4")

    def test_req2_comma_is_quoted(self):
        self.assertEqual(body(to_csv([{"t": "a,b"}])), 't\n"a,b"')

    def test_req2_quote_is_doubled_and_quoted(self):
        self.assertEqual(body(to_csv([{"t": 'say "hi"'}])), 't\n"say ""hi"""')

    def test_req2_newline_is_quoted(self):
        self.assertEqual(body(to_csv([{"t": "one\ntwo"}])), 't\n"one\ntwo"')

    def test_req2_plain_values_stay_unquoted(self):
        self.assertEqual(body(to_csv([{"t": "plain", "n": 3}])), "t,n\nplain,3")

    def test_req3_none_is_empty(self):
        self.assertEqual(body(to_csv([{"a": None, "b": "x"}, {"a": "y", "b": None}])), "a,b\n,x\ny,")

    def test_req4_total_row_at_amount_position(self):
        rows = [{"id": 1, "label": "a", "amount": 10.5}, {"id": 2, "label": "b", "amount": 4.25}]
        self.assert_total_row(to_csv(rows), ["id,label,amount", "1,a,10.5", "2,b,4.25"], 3, 2, 14.75)

    def test_req4_total_row_when_amount_is_the_second_column(self):
        rows = [{"id": 1, "amount": 3}, {"id": 2, "amount": 4}]
        self.assert_total_row(to_csv(rows), ["id,amount", "1,3", "2,4"], 2, 1, 7)

    def test_req4_no_total_without_amount_column(self):
        self.assertEqual(parse(to_csv([{"id": 1, "n": 2}])), [["id", "n"], ["1", "2"]])


if __name__ == "__main__":
    unittest.main()
