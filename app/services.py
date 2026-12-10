from app import guard
from app.db import (
    all_vectors, check_budget, get_conn, get_post, get_post_vector,
    list_posts, log_call, save_post_vector, upsert_post,
)
from app.embeddings import cosine, embed_text
from app.post_analysis import analyze_post


class NotFound(Exception):
    pass


def _prepare(conn, post):
    """Make sure the post has a vector and an analysis. Returns (vector, subject, category)."""
    pid = post["id"]
    vec = get_post_vector(conn, pid)
    if vec is None:
        check_budget(conn)
        vec, usage = embed_text(f"{post['title']}. {post['body']}")
        save_post_vector(conn, pid, vec, usage["model"])
        log_call(conn, "embedding", None, usage, post_id=pid)

    row = conn.execute(
        "SELECT subject, category FROM post_analysis WHERE post_id = ?", (pid,)
    ).fetchone()
    if row is None:
        check_budget(conn)
        result, usage = analyze_post(post["title"], post["body"])
        subject, category = result.subject, result.category.value
        conn.execute(
            "INSERT INTO post_analysis (post_id, subject, category) VALUES (?, ?, ?)",
            (pid, subject, category),
        )
        conn.commit()
        log_call(conn, "text", None, usage, post_id=pid)
    else:
        subject, category = row["subject"], row["category"]
    return vec, subject, category


def create_post(title: str, body: str) -> dict:
    conn = get_conn()
    try:
        pid = upsert_post(conn, {"title": title, "body": body})
        post = get_post(conn, pid)
        _, subject, category = _prepare(conn, post)
        return {"id": pid, "title": title, "subject": subject, "category": category}
    finally:
        conn.close()


def all_posts() -> list[dict]:
    conn = get_conn()
    try:
        return [dict(r) for r in list_posts(conn)]
    finally:
        conn.close()


def post_detail(post_id: int) -> dict:
    conn = get_conn()
    try:
        post = get_post(conn, post_id)
        if post is None:
            raise NotFound(f"post {post_id} not found")
        return dict(post)
    finally:
        conn.close()


def suggest_for_post(post_id: int) -> dict:
    conn = get_conn()
    try:
        post = get_post(conn, post_id)
        if post is None:
            raise NotFound(f"post {post_id} not found")
        vec, subject, category = _prepare(conn, post)
        images = all_vectors(conn)

        guard_post = {"expected_subject": subject, "expected_category": category}
        best, sim, reasons = guard.suggest(guard_post, images, vec)

        ranking = sorted(
            ((cosine(vec, im["vector"]), im) for im in images),
            key=lambda t: t[0], reverse=True,
        )[:5]
        return {
            "post_id": post_id,
            "expected_subject": subject,
            "expected_category": category,
            "decision": "match" if best else "no_confident_match",
            "image": best["filename"] if best else None,
            "similarity": round(sim, 3) if best else None,
            "reasons": reasons,
            "ranking": [
                {"image": im["filename"], "subject": im["subject"], "similarity": round(s, 3)}
                for s, im in ranking
            ],
        }
    finally:
        conn.close()