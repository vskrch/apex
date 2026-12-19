import unittest

from ratelimit.limiter import SlidingWindowLimiter
from ratelimit.middleware import handle_request


class LimiterTests(unittest.TestCase):
    def test_allows_up_to_limit(self):
        t = [0.0]
        lim = SlidingWindowLimiter(2, 10.0, clock=lambda: t[0])
        self.assertEqual(handle_request(lim, "acme", "login")["status"], 200)
        self.assertEqual(handle_request(lim, "acme", "login")["status"], 200)
        self.assertEqual(handle_request(lim, "acme", "login")["status"], 429)


if __name__ == "__main__":
    unittest.main()
