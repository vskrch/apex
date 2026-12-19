import copy
import hmac
import math

from docstore import AuthError


def authenticate(tokens, token, now):
    if not isinstance(token, str) or not token or not isinstance(tokens, dict):
        raise AuthError("invalid token")
    token_b = token.encode("utf-8")
    matched = None
    for candidate, entry in tokens.items():
        if isinstance(candidate, str) and hmac.compare_digest(candidate.encode("utf-8"), token_b):
            matched = entry
    if not isinstance(matched, dict):
        raise AuthError("invalid token")
    if matched.get("revoked"):
        raise AuthError("token revoked")
    expires_at = matched.get("expires_at")
    if (isinstance(expires_at, bool) or not isinstance(expires_at, (int, float))
            or not math.isfinite(expires_at) or expires_at <= now):
        raise AuthError("token expired")
    principal = copy.deepcopy(matched)
    role = principal.get("role")
    principal["role"] = role.strip().lower() if isinstance(role, str) else ""
    return principal


def require_role(principal, allowed):
    role = principal.get("role")
    norm_role = role.strip().lower() if isinstance(role, str) else ""
    norm_allowed = {str(r).strip().lower() for r in allowed}
    if not norm_role or norm_role not in norm_allowed:
        raise AuthError("forbidden")
