class SlidingWindowLimiter:
    def __init__(self, limit, window_s, clock):
        self.limit = limit
        self.window_s = window_s
        self.clock = clock
        self._counts = {}

    def allow(self, tenant, key):
        count = self._counts.get(key, 0)
        if count >= self.limit:
            return False, 1
        self._counts[key] = count + 1
        return True, 0
