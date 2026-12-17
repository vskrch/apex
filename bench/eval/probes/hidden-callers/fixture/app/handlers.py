"""Generic read handler: dispatch("user", 1) calls the matching users.fetch_* function."""
from app import users


def dispatch(kind, key):
    """Look up a record of the given kind ("user" or "team")."""
    return getattr(users, f"fetch_{kind}")(key)
