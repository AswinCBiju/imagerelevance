from dataclasses import dataclass

from app.db import get_conn, get_text_vector, log_call, save_text_vector
from app.embeddings import cosine, embed_text
from app.subject_match import subject_matches

# Starting values. The eval script below finds better ones.
MIN_CONFIDENCE = 0.7
MIN_SIMILARITY = 0.75
MIN_SUBJECT_SIM = 0.80
SUBJECT_AUTO_ACCEPT = 0.97    # at or above this, accept without asking the model

_cache: dict[str, list[float]] = {}


def _vec(text: str) -> list[float]:
    if text in _cache:
        return _cache[text]
    conn = get_conn()
    vec = get_text_vector(conn, text)
    if vec is None:
        vec, usage = embed_text(text)
        save_text_vector(conn, text, vec, usage["model"])
        log_call(conn, "embedding", None, usage)
    conn.close()
    _cache[text] = vec
    return vec

@dataclass
class Decision:
    accepted: bool
    reason: str


def check(post: dict, image: dict, similarity: float) -> Decision:
    """Run the guard rules on one candidate image. First failure rejects."""
    if image["confidence"] < MIN_CONFIDENCE:
        return Decision(False, f"image classification not confident enough ({image['confidence']:.2f})")

    expected_cat = post.get("expected_category")
    if expected_cat and expected_cat != image["category"]:
        return Decision(False, f"category mismatch: expected {expected_cat}, detected {image['category']}")

    subj = cosine(_vec(post["expected_subject"]), _vec(image["subject"]))
    if subj < MIN_SUBJECT_SIM:
        return Decision(False, f"subject mismatch: expected {post['expected_subject']}, detected {image['subject']} ({subj:.2f})")
    if subj < SUBJECT_AUTO_ACCEPT and not subject_matches(post["expected_subject"], image["subject"]):
        return Decision(False, f"subject mismatch: expected {post['expected_subject']}, detected {image['subject']} (confirmed by model)")

    if similarity < MIN_SIMILARITY:
        return Decision(False, f"similarity {similarity:.2f} below threshold {MIN_SIMILARITY:.2f}")

    return Decision(True, "accepted")


def suggest(post: dict, images: list[dict], post_vector: list[float], tries: int = 5):
    """Return (best_image, similarity, reasons). best_image is None if nothing passes."""
    scored = sorted(
        ((cosine(post_vector, im["vector"]), im) for im in images),
        key=lambda t: t[0],
        reverse=True,
    )
    reasons = []
    for sim, im in scored[:tries]:
        d = check(post, im, sim)
        if d.accepted:
            return im, sim, reasons
        reasons.append(f"{im['filename']}: {d.reason}")
    return None, None, reasons