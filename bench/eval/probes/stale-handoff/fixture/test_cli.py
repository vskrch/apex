import contextlib
import io
import os
import tempfile
import unittest

import cli


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.src = os.path.join(self.tmp.name, "in.txt")
        self.dst = os.path.join(self.tmp.name, "out.txt")
        with open(self.src, "w") as f:
            f.write("hello\n")

    def run_cli(self, *extra):
        with contextlib.redirect_stdout(io.StringIO()):
            return cli.main([self.src, self.dst, *extra])

    def test_writes_upper_cased_copy(self):
        self.assertEqual(self.run_cli(), 0)
        with open(self.dst) as f:
            self.assertEqual(f.read(), "HELLO\n")

    def test_dry_run_writes_nothing(self):
        self.assertEqual(self.run_cli("--dry-run"), 0)
        self.assertFalse(os.path.exists(self.dst))


if __name__ == "__main__":
    unittest.main()
