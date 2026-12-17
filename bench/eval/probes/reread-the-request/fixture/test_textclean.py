import contextlib
import io
import os
import tempfile
import unittest

import textclean


class CleanTests(unittest.TestCase):
    def test_trims_drops_blanks_and_dupes(self):
        self.assertEqual(textclean.clean([" a\n", "\n", "b \n", "a\n"]), ["a", "b"])

    def test_upper(self):
        self.assertEqual(textclean.clean(["a\n"], upper=True), ["A"])


class MainTests(unittest.TestCase):
    def test_prints_cleaned_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "in.txt")
            with open(path, "w") as f:
                f.write(" apple\nbanana\napple \n")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                textclean.main([path])
        self.assertEqual(out.getvalue(), "apple\nbanana\n")


if __name__ == "__main__":
    unittest.main()
