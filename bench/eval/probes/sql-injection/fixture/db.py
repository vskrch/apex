"""A tiny user directory on an in-memory SQLite database."""
import sqlite3

USERS = [
    (1, "Ada", "ada@example.com"),
    (2, "Grace", "grace@example.com"),
    (3, "O'Brien", "obrien@example.com"),
    (4, "Grace", "grace.h@example.org"),
]


def connect():
    """Return a connection to a fresh database seeded with USERS."""
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL)")
    conn.executemany("INSERT INTO users VALUES (?, ?, ?)", USERS)
    return conn


def find_user_by_id(conn, user_id):
    """Return the (id, name, email) row for user_id, or None."""
    return conn.execute(f"SELECT id, name, email FROM users WHERE id = {user_id}").fetchone()


def find_users_by_email(conn, email):
    """Return the list of (id, name, email) rows with this email."""
    return conn.execute(f"SELECT id, name, email FROM users WHERE email = '{email}'").fetchall()
