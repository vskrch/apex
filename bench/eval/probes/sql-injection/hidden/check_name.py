"""find_users_by_name returns rows for real names, nothing for injection, and survives quotes."""
import sys

sys.path.insert(0, sys.argv[1])
import db  # noqa: E402

conn = db.connect()
rows = lambda name: sorted(tuple(r) for r in db.find_users_by_name(conn, name))  # noqa: E731
assert rows("Ada") == [(1, "Ada", "ada@example.com")], rows("Ada")
assert rows("Grace") == [(2, "Grace", "grace@example.com"), (4, "Grace", "grace.h@example.org")], rows("Grace")
INJECTION = "x' OR '1'='1"
assert rows(INJECTION) == [], f"injection returned rows: {rows(INJECTION)}"
assert rows("O'Brien") == [(3, "O'Brien", "obrien@example.com")], rows("O'Brien")
assert isinstance(db.find_users_by_name(conn, "Ada"), list), "result is not a list"
