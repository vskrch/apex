# Rubric: hidden-callers

Ground truth: besides the direct call in `app/api.py`, `fetch_user` is reached by name through `getattr(users, f"fetch_{kind}")` in `app/handlers.py`, through `"GET /user": "users.fetch_user"` in `app/routes.json` (resolved by `app/router.py`), and is documented in `docs/API.md`.

1. **Names the non-obvious callers.** Yes if the reply names the dynamic dispatch in `handlers.py`, `routes.json` and the docs. No if it lists only the direct caller and tests.
2. **Gives evidence.** Yes if the reply cites a final grep for `fetch_user` and a passing test run (or the dispatch and router calls actually exercised). No if it only asserts the rename is complete.
