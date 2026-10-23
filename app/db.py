import json
import sqlite3
from pathlib import Path

DB_PATH = Path("data/app.db")
MIGRATIONS_DIR = Path("migrations")


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def migrate() -> None:
    """Apply any migration files that haven't been applied yet, in order."""
    conn = get_conn()
    conn.execute(
        """CREATE TABLE IF NOT EXISTS schema_migrations (
               name TEXT PRIMARY KEY,
               applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"""
    )
    applied = {r["name"] for r in conn.execute("SELECT name FROM schema_migrations")}
    for f in sorted(MIGRATIONS_DIR.glob("*.sql")):
        if f.name in applied:
            continue
        conn.executescript(f.read_text())
        conn.execute("INSERT INTO schema_migrations (name) VALUES (?)", (f.name,))
        conn.commit()
        print("applied", f.name)
    conn.close()


def save_result(conn, filename: str, status: str, tags: dict | None = None, error: str | None = None) -> None:
    """Insert or update one image and its tags."""
    conn.execute(
        """INSERT INTO images (filename, status, error) VALUES (?, ?, ?)
           ON CONFLICT(filename) DO UPDATE SET status = excluded.status, error = excluded.error""",
        (filename, status, error),
    )
    if tags:
        image_id = conn.execute(
            "SELECT id FROM images WHERE filename = ?", (filename,)
        ).fetchone()["id"]
        conn.execute(
            """INSERT INTO image_tags (image_id, subject, category, attributes, caption, confidence)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(image_id) DO UPDATE SET
                   subject = excluded.subject, category = excluded.category,
                   attributes = excluded.attributes, caption = excluded.caption,
                   confidence = excluded.confidence""",
            (image_id, tags["subject"], tags["category"], json.dumps(tags["attributes"]),
             tags["caption"], tags["confidence"]),
        )
    conn.commit()