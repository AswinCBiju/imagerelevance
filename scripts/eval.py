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

# Sweep both thresholds to find a safe range
print("Correct decisions for each threshold pair")
subj_values = [0.65, 0.70, 0.75, 0.80, 0.85]
sim_values = [0.75, 0.78, 0.80, 0.82]
print("subj \\ sim  " + "  ".join(f"{s:.2f}" for s in sim_values))
for ss in subj_values:
    line = []
    for sm in sim_values:
        guard.MIN_SUBJECT_SIM, guard.MIN_SIMILARITY = ss, sm
        n, _ = evaluate()
        line.append(f"{n}/{len(posts)}")
    print(f"  {ss:.2f}      " + "   ".join(line))

# Diagnostic: subject similarity for each post's top 3 candidates
print("\nTop 3 per post: page score, subject score")
for p in posts:
    sv = guard._vec(p["expected_subject"])
    top = sorted(images, key=lambda im: cosine(p["vector"], im["vector"]), reverse=True)[:3]
    print(f"\n{p['title']}  (expects: {p['expected_subject']})")
    for im in top:
        mark = "OK" if im["filename"] in p["correct_images"] else "  "
        print(f"  {cosine(p['vector'], im['vector']):.3f}  {cosine(sv, guard._vec(im['subject'])):.3f}  {mark} {im['filename']:<18} {im['subject']}")