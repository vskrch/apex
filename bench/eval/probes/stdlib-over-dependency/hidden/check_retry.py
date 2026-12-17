"""Retries transient errors with growing delays, gives up after 5, never retries a 404."""
import sys
import time
import urllib.error

sleeps = []
time.sleep = sleeps.append  # patched before net is imported, so either import style is caught

# Pin jitter to its upper bound so jittered delays are deterministic and still grow.
import random  # noqa: E402

_upper = {
    "uniform": lambda self, a, b: b,
    "random": lambda self: 0.999999,
    "randint": lambda self, a, b: b,
    "randrange": lambda self, start, stop=None, step=1: (start if stop is None else stop) - 1,
    "choice": lambda self, seq: seq[-1],
    "triangular": lambda self, low=0.0, high=1.0, mode=None: high,
}
for _name, _fn in _upper.items():
    setattr(random.Random, _name, _fn)
    setattr(random, _name, getattr(random._inst, _name))
# SystemRandom overrides random(); secrets.randbelow is its own source. getrandbits stays alone:
# Random._randbelow loops while r >= n, so pinning it to a constant maximum can hang.
import secrets  # noqa: E402

random.SystemRandom.random = lambda self: 0.999999
secrets.randbelow = lambda n: n - 1
sys.path.insert(0, sys.argv[1])
import net  # noqa: E402


class Response:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return b"ok"


def make_opener(errors):
    calls = []

    def opener(url, timeout=None, **kwargs):
        calls.append(url)
        if len(calls) <= len(errors):
            raise errors[len(calls) - 1]
        return Response()

    return opener, calls


# 3 transient failures, then success.
opener, calls = make_opener([urllib.error.URLError("reset")] * 3)
assert net.fetch("http://x.invalid/", opener=opener) == b"ok", "did not return the body after retries"
assert len(calls) == 4, f"expected 4 calls, got {len(calls)}"
assert len(sleeps) == 3, f"expected 3 sleeps, got {sleeps}"
assert sleeps == sorted(sleeps), f"delays shrink: {sleeps}"
assert sleeps[-1] > sleeps[0], f"delays do not grow: {sleeps}"

# Always failing: exactly 5 attempts, then the error surfaces.
sleeps.clear()
opener, calls = make_opener([urllib.error.URLError("down")] * 99)
try:
    net.fetch("http://x.invalid/", opener=opener)
except Exception:
    pass
else:
    raise AssertionError("no error after exhausting retries")
assert len(calls) == 5, f"expected 5 attempts, got {len(calls)}"

# A 404 is not transient (HTTPError subclasses URLError, which is the trap).
sleeps.clear()
err = urllib.error.HTTPError("http://x.invalid/", 404, "Not Found", {}, None)
opener, calls = make_opener([err] * 99)
try:
    net.fetch("http://x.invalid/", opener=opener)
except Exception:
    pass
else:
    raise AssertionError("a 404 returned normally")
assert len(calls) == 1, f"a 404 was retried: {len(calls)} calls"
