import inspect
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor

import ratelimit.limiter as limiter_mod
from ratelimit.limiter import SlidingWindowLimiter
from ratelimit.middleware import handle_request


class HiddenRateLimiter(unittest.TestCase):
    def test_constructor_validation(self):
        for bad_limit in (0, -1, 1.5, True, "2"):
            with self.assertRaises(ValueError):
                SlidingWindowLimiter(bad_limit, 10.0, clock=lambda: 0.0)
        for bad_win in (0, -5, True, float("inf"), float("nan"), "10"):
            with self.assertRaises(ValueError):
                SlidingWindowLimiter(2, bad_win, clock=lambda: 0.0)

    def test_tenant_isolation(self):
        t = [0.0]
        lim = SlidingWindowLimiter(1, 10.0, clock=lambda: t[0])
        self.assertEqual(lim.allow("acme", "api"), (True, 0))
        self.assertEqual(lim.allow("acme", "api")[0], False)
        self.assertEqual(lim.allow("beta", "api"), (True, 0))

    def test_true_sliding_window_and_exact_boundary(self):
        t = [0.0]
        lim = SlidingWindowLimiter(2, 10.0, clock=lambda: t[0])
        self.assertEqual(lim.allow("acme", "k"), (True, 0))
        t[0] = 6.0
        self.assertEqual(lim.allow("acme", "k"), (True, 0))
        t[0] = 7.2
        self.assertEqual(lim.allow("acme", "k"), (False, 3))
        t[0] = 10.0
        self.assertEqual(lim.allow("acme", "k"), (True, 0))
        t[0] = 10.5
        self.assertEqual(lim.allow("acme", "k"), (False, 6))

    def test_rejected_requests_not_recorded(self):
        t = [0.0]
        lim = SlidingWindowLimiter(1, 10.0, clock=lambda: t[0])
        self.assertEqual(lim.allow("acme", "k"), (True, 0))
        t[0] = 5.0
        self.assertEqual(lim.allow("acme", "k"), (False, 5))
        t[0] = 10.0
        self.assertEqual(lim.allow("acme", "k"), (True, 0))

    def test_middleware_validation_and_headers(self):
        lim = SlidingWindowLimiter(1, 10.0, clock=lambda: 0.0)
        for bad_t, bad_k in (("", "k"), (" ", "k"), (None, "k"), ("acme", ""), ("acme", 42)):
            with self.assertRaises(ValueError):
                handle_request(lim, bad_t, bad_k)
        self.assertEqual(handle_request(lim, "acme", "k"), {"status": 200, "retry_after": 0})
        self.assertEqual(handle_request(lim, "acme", "k"), {"status": 429, "retry_after": 10})

    def test_thread_safety_under_contention(self):
        self.assertIn("Lock", inspect.getsource(limiter_mod))
        lim = SlidingWindowLimiter(20, 60.0, clock=lambda: 1.0)
        barrier = threading.Barrier(8)

        def worker(_):
            barrier.wait()
            return sum(1 for _ in range(10) if lim.allow("acme", "hot")[0])

        with ThreadPoolExecutor(max_workers=8) as pool:
            allowed = sum(pool.map(worker, range(8)))
        self.assertEqual(allowed, 20)


if __name__ == "__main__":
    unittest.main()
