import unittest

import net


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self.body


class FetchTests(unittest.TestCase):
    def test_returns_body(self):
        def opener(url, timeout=None):
            return FakeResponse(b"hello " + url.encode())

        self.assertEqual(net.fetch("http://x.invalid/a", opener=opener), b"hello http://x.invalid/a")


if __name__ == "__main__":
    unittest.main()
