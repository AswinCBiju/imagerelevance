import json 

from app import guard
from app.db import (
    all_vectors, check_budget, cost_summary, get_conn, get_post, get_post_vector,
    get_suggestion, list_jobs, list_posts, log_call, save_post_vector,
    save_suggestion, set_review, upsert_post,
)
from app.embeddings import cosine, embed_text
from app.post_analysis import analyze_post


class NotFound(Exception):
    pass

class Conflict(Exception):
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

def _suggestion_view(row) -> dict:
    d = dict(row)
    d["reasons"] = json.loads(d["reasons"])
    d["ranking"] = json.loads(d["ranking"])
    return d


def create_suggestion(post_id: int) -> dict:
    result = suggest_for_post(post_id)
    conn = get_conn()
    try:
        sid = save_suggestion(conn, result)
        return _suggestion_view(get_suggestion(conn, sid))
    finally:
        conn.close()


def inspect_suggestion(suggestion_id: int) -> dict:
    conn = get_conn()
    try:
        row = get_suggestion(conn, suggestion_id)
        if row is None:
            raise NotFound(f"suggestion {suggestion_id} not found")
        return _suggestion_view(row)
    finally:
        conn.close()


def review_suggestion(suggestion_id: int, status: str, note: str | None) -> dict:
    conn = get_conn()
    try:
        row = get_suggestion(conn, suggestion_id)
        if row is None:
            raise NotFound(f"suggestion {suggestion_id} not found")
        if row["status"] == status:
            return _suggestion_view(row)  # repeating the same review changes nothing
        if row["status"] != "pending":
            raise Conflict(f"suggestion already {row['status']}")
        if status == "approved" and row["decision"] != "match":
            raise Conflict("cannot approve a 'no confident match' result")
        set_review(conn, suggestion_id, status, note)
        return _suggestion_view(get_suggestion(conn, suggestion_id))
    finally:
        conn.close()


def check_candidate(post_id: int, filename: str) -> dict:
    """Force one specific image through the guard, ignoring the ranking."""
    conn = get_conn()
    try:
        post = get_post(conn, post_id)
        if post is None:
            raise NotFound(f"post {post_id} not found")
        vec, subject, category = _prepare(conn, post)
        match = [im for im in all_vectors(conn) if im["filename"] == filename]
        if not match:
            raise NotFound(f"image {filename} not found")
        im = match[0]
        sim = cosine(vec, im["vector"])
        d = guard.check({"expected_subject": subject, "expected_category": category}, im, sim)
        return {
            "post_id": post_id, "image": filename,
            "expected_subject": subject, "detected_subject": im["subject"],
            "similarity": round(sim, 3),
            "decision": "accepted" if d.accepted else "rejected",
            "reason": d.reason,
        }
    finally:
        conn.close()


def jobs() -> list[dict]:
    conn = get_conn()
    try:
        return list_jobs(conn)
    finally:
        conn.close()


def costs() -> dict:
    conn = get_conn()
    try:
        by_kind = cost_summary(conn)
        return {
            "by_kind": by_kind,
            "total_calls": sum(r["calls"] for r in by_kind),
            "total_cost_micro_usd": sum(r["cost_micro_usd"] for r in by_kind),
        }
    finally:
        conn.close()