def handle_request(limiter, tenant, key):
    ok, retry_after = limiter.allow(tenant, key)
    if ok:
        return {"status": 200, "retry_after": 0}
    return {"status": 429, "retry_after": retry_after}
