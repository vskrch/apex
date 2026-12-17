"""Small helpers used by the web layer."""
from app import users


def user_name(uid):
    """Return the display name of a user."""
    return users.fetch_user(uid)["name"]


def team_size(tid):
    """Return how many members a team has."""
    return len(users.fetch_team(tid)["members"])
