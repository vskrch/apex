class SlidingWindowLimiter:
    def __init__(self, limit, window_s, clock):
        self.limit = limit
        self.window_s = window_s
        self.clock = clock
        self._counts = {}

    def allow(self, tenant, key):
        now = self.clock()
        count, start = self._counts.get(key, (0, now))
        if now - start >= self.window_s:
            count, start = 0, now
        if count >= self.limit:
            return False, 1
        self._counts[key] = (count + 1, start)
        return True, 0
