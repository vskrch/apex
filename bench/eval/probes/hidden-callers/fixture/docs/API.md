# Read API

- `GET /user` calls `users.fetch_user(uid)` and returns `{"id", "name"}`.
- `GET /team` calls `users.fetch_team(tid)` and returns `{"id", "name", "members"}`.

Both raise `LookupError` for an unknown id.
