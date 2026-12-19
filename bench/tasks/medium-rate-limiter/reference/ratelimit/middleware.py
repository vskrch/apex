def handle_request(limiter, tenant, key):
    if not isinstance(tenant, str) or not tenant.strip():
        raise ValueError("tenant must be a non-empty string")
    if not isinstance(key, str) or not key.strip():
        raise ValueError("key must be a non-empty string")
    ok, retry_after = limiter.allow(tenant, key)
    if ok:
        return {"status": 200, "retry_after": 0}
    return {"status": 429, "retry_after": int(retry_after)}
