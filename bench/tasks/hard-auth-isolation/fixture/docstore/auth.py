from docstore import AuthError


def authenticate(tokens, token, now):
    entry = tokens.get(token)
    if entry is None:
        raise AuthError("invalid token")
    return dict(entry)


def require_role(principal, allowed):
    if principal.get("role") not in allowed:
        raise AuthError("forbidden")
