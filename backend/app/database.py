"""
SQLite database for user accounts and daily usage tracking.
DB file is created automatically at backend/users.db on first startup.
"""

import sqlite3
from pathlib import Path
from datetime import date

DB_PATH = Path(__file__).parent.parent / "users.db"


def _conn():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    """Create tables if they don't exist. Called at app startup."""
    with _conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                email         TEXT    UNIQUE NOT NULL,
                password_hash TEXT    NOT NULL,
                is_admin      INTEGER DEFAULT 0,
                created_at    TEXT    DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Add is_admin column to existing DBs that were created without it
        try:
            conn.execute("ALTER TABLE users ADD COLUMN is_admin INTEGER DEFAULT 0")
        except Exception:
            pass   # column already exists — ignore
        conn.execute("""
            CREATE TABLE IF NOT EXISTS usage_log (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                date    TEXT    NOT NULL,
                count   INTEGER DEFAULT 0,
                UNIQUE(user_id, date),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        conn.commit()


def seed_admin(email: str, password_hash: str):
    """
    Ensure the admin account exists with is_admin=1.
    Creates it if missing; upgrades to admin if it already exists as a normal user.
    Safe to call on every startup.
    """
    with _conn() as conn:
        row = conn.execute(
            "SELECT id, is_admin FROM users WHERE email = ?", (email,)
        ).fetchone()

        if row is None:
            conn.execute(
                "INSERT INTO users (email, password_hash, is_admin) VALUES (?, ?, 1)",
                (email, password_hash),
            )
        elif not row["is_admin"]:
            # Existing account — promote to admin and update password
            conn.execute(
                "UPDATE users SET is_admin = 1, password_hash = ? WHERE id = ?",
                (password_hash, row["id"]),
            )
        conn.commit()


# ── User CRUD ─────────────────────────────────────────────────────────────────

def create_user(email: str, password_hash: str) -> dict:
    with _conn() as conn:
        cur = conn.execute(
            "INSERT INTO users (email, password_hash, is_admin) VALUES (?, ?, 0)",
            (email.lower().strip(), password_hash),
        )
        conn.commit()
        return {"id": cur.lastrowid, "email": email.lower().strip(), "is_admin": 0}


def get_user_by_email(email: str) -> dict | None:
    with _conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email.lower().strip(),),
        ).fetchone()
        return dict(row) if row else None


def get_user_by_id(user_id: int) -> dict | None:
    with _conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        return dict(row) if row else None


# ── Usage tracking ────────────────────────────────────────────────────────────

def get_daily_usage(user_id: int) -> int:
    today = date.today().isoformat()
    with _conn() as conn:
        row = conn.execute(
            "SELECT count FROM usage_log WHERE user_id = ? AND date = ?",
            (user_id, today),
        ).fetchone()
        return row["count"] if row else 0


def increment_usage(user_id: int) -> int:
    """Increment today's count and return the new total."""
    today = date.today().isoformat()
    with _conn() as conn:
        conn.execute("""
            INSERT INTO usage_log (user_id, date, count) VALUES (?, ?, 1)
            ON CONFLICT(user_id, date) DO UPDATE SET count = count + 1
        """, (user_id, today))
        conn.commit()
        row = conn.execute(
            "SELECT count FROM usage_log WHERE user_id = ? AND date = ?",
            (user_id, today),
        ).fetchone()
        return row["count"]
