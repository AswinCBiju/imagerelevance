import json
from pathlib import Path

from app import guard
from app.db import (
    all_vectors, get_conn, get_post_vector, log_call,
    migrate, save_post_vector, upsert_post,
)
from app.embeddings import embed_text

migrate()
conn = get_conn()
images = all_vectors(conn)
posts = json.loads(Path("data/posts.json").read_text())

# Load each post's saved vector. Embed (and log the cost) only the first time.
new_embeddings = 0
for p in posts:
    post_id = upsert_post(conn, p)
    vec = get_post_vector(conn, post_id)
    if vec is None:
        vec, usage = embed_text(f"{p['title']}. {p['body']}")
        save_post_vector(conn, post_id, vec, usage["model"])
        log_call(conn, "embedding", None, usage, post_id=post_id)
        new_embeddings += 1
    p["vector"] = vec
    row = conn.execute(
        "SELECT subject, category FROM post_analysis WHERE post_id = ?", (post_id,)
    ).fetchone()
    if row:
        p["hand_subject"] = p["expected_subject"]
        p["expected_subject"] = row["subject"]
        p["expected_category"] = row["category"]
print(f"new post embeddings this run: {new_embeddings}")


def evaluate():
    right = 0
    rows = []
    for p in posts:
        img, sim, reasons = guard.suggest(p, images, p["vector"])
        if p["correct_images"]:
            ok = img is not None and img["filename"] in p["correct_images"]
        else:
            ok = img is None
        right += ok
        rows.append((p, img, sim, reasons, ok))
    return right, rows


right, rows = evaluate()
print(f"MIN_SIMILARITY={guard.MIN_SIMILARITY}  MIN_SUBJECT_SIM={guard.MIN_SUBJECT_SIM}")
for p, img, sim, reasons, ok in rows:
    result = f"ACCEPT {img['filename']} ({sim:.3f})" if img else "NO CONFIDENT MATCH"
    print(f"  {'right' if ok else 'WRONG':<6} {p['title'][:34]:<35} {result}")
    if not ok:
        for r in reasons[:2]:
            print(f"           - {r}")

answerable = [r for r in rows if r[0]["correct_images"]]
unanswerable = [r for r in rows if not r[0]["correct_images"]]
top1 = sum(r[4] for r in answerable)
refused = sum(r[4] for r in unanswerable)
wrong_accepts = sum(1 for r in rows if r[1] is not None and not r[4])

print(f"\nOverall: {right}/{len(posts)} correct")
print(f"Top-1 precision (posts with a right answer): {top1}/{len(answerable)} = {top1 / len(answerable):.1%}")
print(f"Correct refusals (posts with no right answer): {refused}/{len(unanswerable)}")
print(f"Wrong suggestions shown to a user: {wrong_accepts}\n")