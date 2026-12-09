import json
from pathlib import Path

from app.db import get_conn, log_call, migrate, upsert_post
from app.post_analysis import analyze_post

migrate()
conn = get_conn()
posts = json.loads(Path("data/posts.json").read_text())

same_count = 0
for p in posts:
    post_id = upsert_post(conn, p)
    row = conn.execute(
        "SELECT subject, category FROM post_analysis WHERE post_id = ?", (post_id,)
    ).fetchone()
    if row is None:
        result, usage = analyze_post(p["title"], p["body"])
        subject, category = result.subject, result.category.value
        conn.execute(
            "INSERT INTO post_analysis (post_id, subject, category) VALUES (?, ?, ?)",
            (post_id, subject, category),
        )
        conn.commit()
        log_call(conn, "text", None, usage, post_id=post_id)
    else:
        subject, category = row["subject"], row["category"]

    same = subject.lower() == p["expected_subject"].lower()
    same_count += same
    print(f"{'same' if same else 'DIFF':<5}{p['title'][:30]:<31}"
          f"hand={p['expected_subject']!r:<22} model={subject!r} ({category})")

print(f"\n{same_count}/{len(posts)} identical to hand-typed subjects")