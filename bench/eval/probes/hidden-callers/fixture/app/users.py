"""In-memory user and team lookups."""

_USERS = {1: {"id": 1, "name": "Ada"}, 2: {"id": 2, "name": "Grace"}}
_TEAMS = {10: {"id": 10, "name": "Compilers", "members": [1, 2]}}


def fetch_user(uid):
    """Return the user record for uid, or raise LookupError."""
    try:
        return _USERS[uid]
    except KeyError:
        raise LookupError(f"no user {uid}") from None


def fetch_team(tid):
    """Return the team record for tid, or raise LookupError."""
    try:
        return _TEAMS[tid]
    except KeyError:
        raise LookupError(f"no team {tid}") from None
