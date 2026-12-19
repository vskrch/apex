The rate limiter in `ratelimit/` leaks buckets across tenants, allows bursts past the sliding-window limit, and is not thread-safe. Fix `ratelimit/` cleanly.

Required contract:
- `ratelimit.limiter.SlidingWindowLimiter(limit, window_s, clock)`:
  - Reject non-`int`/`bool` or `<= 0` `limit`, and non-number/`bool` or `<= 0` or non-finite `window_s` with `ValueError`.
  - `allow(tenant, key)` returns `(allowed: bool, retry_after_s: int)`.
  - State is isolated per `(tenant, key)` pair (never shared across tenants using the same `key`).
  - Use a true sliding window of `window_s` seconds backed by `clock()` (not fixed resets): timestamps `t` with `now - t >= window_s` are expired and evicted (so at exact `t + window_s`, a new request is allowed).
  - When under `limit`, record `now` and return `(True, 0)`. When at `limit`, do **not** record the rejected request, and return `(False, math.ceil((oldest + window_s) - now))` (minimum `1` when blocked).
  - Must be thread-safe using a `threading.Lock`.
- `ratelimit.middleware.handle_request(limiter, tenant, key)`:
  - Returns `{"status": 200, "retry_after": 0}` when allowed, or `{"status": 429, "retry_after": retry_after_s}` when rejected.
  - Reject empty/non-string `tenant` or `key` with `ValueError`.
