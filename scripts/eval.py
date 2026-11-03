import json
from pathlib import Path

from app import guard
from app.db import all_vectors, get_conn, migrate
from app.embeddings import embed_text, cosine

migrate()
conn = get_conn()
images = all_vectors(conn)
posts = json.loads(Path("data/posts.json").read_text())

# Embed each post once, so tuning doesn't cost extra API calls
for p in posts:
    p["vector"], _ = embed_text(f"{p['title']}. {p['body']}")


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


# Current thresholds, post by post
right, rows = evaluate()
print(f"MIN_SIMILARITY={guard.MIN_SIMILARITY}  MIN_SUBJECT_SIM={guard.MIN_SUBJECT_SIM}")
for p, img, sim, reasons, ok in rows:
    result = f"ACCEPT {img['filename']} ({sim:.3f})" if img else "NO CONFIDENT MATCH"
    print(f"  {'right' if ok else 'WRONG':<6} {p['title'][:34]:<35} {result}")
    if not ok:
        for r in reasons[:2]:
            print(f"           - {r}")
print(f"\n{right}/{len(posts)} correct\n")

