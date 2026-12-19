import collections
import math
import threading


class SlidingWindowLimiter:
    def __init__(self, limit, window_s, clock):
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError("limit must be a positive int")
        if isinstance(window_s, bool) or not isinstance(window_s, (int, float)) or not math.isfinite(window_s) or window_s <= 0:
            raise ValueError("window_s must be a positive finite number")
        self.limit = limit
        self.window_s = float(window_s)
        self.clock = clock
        self._lock = threading.Lock()
        self._buckets = {}

    def allow(self, tenant, key):
        with self._lock:
            now = float(self.clock())
            bucket = self._buckets.setdefault((tenant, key), collections.deque())
            while bucket and (now - bucket[0]) >= self.window_s:
                bucket.popleft()
            if len(bucket) >= self.limit:
                wait = max(1, math.ceil((bucket[0] + self.window_s) - now))
                return False, int(wait)
            bucket.append(now)
            return True, 0
