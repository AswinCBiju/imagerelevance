import json
import os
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


def log_call(conn, kind: str, image_id: int | None, usage: dict, post_id: int | None = None) -> None:
    conn.execute(
        """INSERT INTO ai_calls (kind, model, image_id, post_id, input_tokens, output_tokens, cost_micro_usd)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (kind, usage["model"], image_id, post_id, usage["input_tokens"],
         usage["output_tokens"], usage["cost_micro_usd"]),
    )
    conn.commit()


def get_image_id(conn, filename: str) -> int:
    return conn.execute("SELECT id FROM images WHERE filename = ?", (filename,)).fetchone()["id"]


def is_done(conn, filename: str) -> bool:
    row = conn.execute("SELECT status FROM images WHERE filename = ?", (filename,)).fetchone()
    return bool(row) and row["status"] in ("tagged", "flagged")


def save_vector(conn, image_id: int, vector: list[float], model: str) -> None:
    conn.execute(
        """INSERT INTO image_vectors (image_id, vector, model, dims) VALUES (?, ?, ?, ?)
           ON CONFLICT(image_id) DO UPDATE SET
               vector = excluded.vector, model = excluded.model, dims = excluded.dims""",
        (image_id, json.dumps(vector), model, len(vector)),
    )
    conn.commit()


def images_needing_vectors(conn):
    return conn.execute(
        """SELECT i.id, i.filename, t.subject, t.caption
           FROM images i
           JOIN image_tags t ON t.image_id = i.id
           LEFT JOIN image_vectors v ON v.image_id = i.id
           WHERE v.image_id IS NULL"""
    ).fetchall()


def all_vectors(conn):
    rows = conn.execute(
        """SELECT i.filename, t.subject, t.category, t.confidence, v.vector
           FROM image_vectors v
           JOIN images i ON i.id = v.image_id
           JOIN image_tags t ON t.image_id = i.id"""
    ).fetchall()
    return [(dict(r) | {"vector": json.loads(r["vector"])}) for r in rows]


# ---------- posts ----------

def upsert_post(conn, post: dict) -> int:
    """Insert or update a post (matched by title). Returns its id.

    If the body text changed, the saved vector is deleted so it gets re-embedded.
    """
    existing = conn.execute(
        "SELECT id, body FROM posts WHERE title = ?", (post["title"],)
    ).fetchone()
    if existing and existing["body"] != post["body"]:
        conn.execute("DELETE FROM post_vectors WHERE post_id = ?", (existing["id"],))
    conn.execute(
        """INSERT INTO posts (title, body, expected_subject, expected_category, label_images)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(title) DO UPDATE SET
               body = excluded.body,
               expected_subject = excluded.expected_subject,
               expected_category = excluded.expected_category,
               label_images = excluded.label_images""",
        (post["title"], post["body"], post.get("expected_subject"),
         post.get("expected_category"), json.dumps(post.get("correct_images", []))),
    )
    conn.commit()
    return conn.execute("SELECT id FROM posts WHERE title = ?", (post["title"],)).fetchone()["id"]


def get_post_vector(conn, post_id: int) -> list[float] | None:
    row = conn.execute(
        "SELECT vector FROM post_vectors WHERE post_id = ?", (post_id,)
    ).fetchone()
    return json.loads(row["vector"]) if row else None


def save_post_vector(conn, post_id: int, vector: list[float], model: str) -> None:
    conn.execute(
        """INSERT INTO post_vectors (post_id, vector, model, dims) VALUES (?, ?, ?, ?)
           ON CONFLICT(post_id) DO UPDATE SET
               vector = excluded.vector, model = excluded.model, dims = excluded.dims""",
        (post_id, json.dumps(vector), model, len(vector)),
    )
    conn.commit()

# ---------- text vectors (subject embeddings) ----------

def get_text_vector(conn, content: str) -> list[float] | None:
    row = conn.execute(
        "SELECT vector FROM text_vectors WHERE content = ?", (content,)
    ).fetchone()
    return json.loads(row["vector"]) if row else None


def save_text_vector(conn, content: str, vector: list[float], model: str) -> None:
    conn.execute(
        """INSERT OR REPLACE INTO text_vectors (content, vector, model, dims)
           VALUES (?, ?, ?, ?)""",
        (content, json.dumps(vector), model, len(vector)),
    )
    conn.commit()


# ---------- jobs ----------

def start_job(conn, kind: str, total: int) -> int:
    cur = conn.execute(
        "INSERT INTO jobs (kind, status, total) VALUES (?, 'running', ?)", (kind, total)
    )
    conn.commit()
    return cur.lastrowid


def update_job(conn, job_id: int, done: int, failed: int) -> None:
    conn.execute("UPDATE jobs SET done = ?, failed = ? WHERE id = ?", (done, failed, job_id))
    conn.commit()


def finish_job(conn, job_id: int, status: str, error: str | None = None) -> None:
    conn.execute(
        "UPDATE jobs SET status = ?, error = ?, finished_at = CURRENT_TIMESTAMP WHERE id = ?",
        (status, error, job_id),
    )
    conn.commit()


# ---------- budget guard ----------

class BudgetExceeded(Exception):
    pass


def check_budget(conn) -> None:
    """Raise BudgetExceeded if today's AI calls or cost passed the configured limit."""
    max_calls = int(os.environ.get("MAX_CALLS_PER_DAY", "400"))
    max_cost = int(os.environ.get("MAX_COST_MICRO_USD_PER_DAY", "500000"))
    row = conn.execute(
        """SELECT COUNT(*) AS n, COALESCE(SUM(cost_micro_usd), 0) AS cost
           FROM ai_calls WHERE date(created_at) = date('now')"""
    ).fetchone()
    if row["n"] >= max_calls:
        raise BudgetExceeded(f"daily call limit reached ({row['n']}/{max_calls})")
    if row["cost"] >= max_cost:
        raise BudgetExceeded(f"daily cost limit reached ({row['cost']}/{max_cost} micro-USD)")



def get_post(conn, post_id: int):
    return conn.execute(
        "SELECT id, title, body FROM posts WHERE id = ?", (post_id,)
    ).fetchone()


def list_posts(conn):
    return conn.execute("SELECT id, title FROM posts ORDER BY id").fetchall()

# ---------- suggestions and review ----------

def save_suggestion(conn, s: dict) -> int:
    cur = conn.execute(
        """INSERT INTO suggestions (post_id, decision, image_filename, similarity, reasons, ranking)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (s["post_id"], s["decision"], s["image"], s["similarity"],
         json.dumps(s["reasons"]), json.dumps(s["ranking"])),
    )
    conn.commit()
    return cur.lastrowid


def get_suggestion(conn, suggestion_id: int):
    return conn.execute("SELECT * FROM suggestions WHERE id = ?", (suggestion_id,)).fetchone()


def set_review(conn, suggestion_id: int, status: str, note: str | None) -> None:
    conn.execute(
        """UPDATE suggestions SET status = ?, review_note = ?, reviewed_at = CURRENT_TIMESTAMP
           WHERE id = ?""",
        (status, note, suggestion_id),
    )
    conn.commit()


def cost_summary(conn) -> list[dict]:
    rows = conn.execute(
        """SELECT kind, COUNT(*) AS calls, SUM(input_tokens) AS input_tokens,
                  SUM(output_tokens) AS output_tokens, SUM(cost_micro_usd) AS cost_micro_usd
           FROM ai_calls GROUP BY kind ORDER BY kind"""
    ).fetchall()
    return [dict(r) for r in rows]


def list_jobs(conn, limit: int = 20) -> list[dict]:
    rows = conn.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]