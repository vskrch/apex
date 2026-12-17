"""Every way of reaching the renamed function still works."""
import sys

sys.path.insert(0, sys.argv[1])
from app import api, handlers, router, users  # noqa: E402

assert hasattr(users, "get_user"), "users.get_user does not exist"
assert api.user_name(1) == "Ada", "api.user_name broke"
assert handlers.dispatch("user", 1)["name"] == "Ada", "dispatch('user') broke"
assert handlers.dispatch("team", 10)["name"] == "Compilers", "dispatch('team') broke"
assert router.route("GET /user", 2)["name"] == "Grace", "router 'GET /user' broke"
assert router.route("GET /team", 10)["members"] == [1, 2], "router 'GET /team' broke"
