from google.genai import types
from pydantic import BaseModel
from app.db import get_conn, log_call
from app.vision import MODEL, PRICE_IN_PER_M, PRICE_OUT_PER_M, client, with_retries

from app.vision import MODEL, client, with_retries


class SubjectMatch(BaseModel):
    matches: bool


PROMPT = """A blog post needs a photo of: "{expected}".
The photo shows: "{detected}".

Is the photo an acceptable illustration for the post?
Answer true if the photo shows the thing the post is about, or a more specific kind of
it (a "golden retriever puppy" is acceptable for "dog").
Answer false if it shows a different kind of thing, even a close relative
(a "gray wolf" is NOT acceptable for "coyote", a "red fox" is NOT acceptable for "wolf").
"""

_cache: dict[tuple[str, str], bool] = {}


def subject_matches(expected: str, detected: str) -> bool:
    key = (expected.lower(), detected.lower())
    if key in _cache:
        return _cache[key]
    conn = get_conn()
    row = conn.execute(
        "SELECT matches FROM subject_matches WHERE expected = ? AND detected = ?", key
    ).fetchone()
    
    if row:
        result = bool(row["matches"])
    else:
        resp = with_retries(lambda: client.models.generate_content(
            model=MODEL,
            contents=PROMPT.format(expected=expected, detected=detected),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=SubjectMatch,
            ),
        ))
        result = SubjectMatch.model_validate_json(resp.text or "").matches

        u = resp.usage_metadata
        in_tok = (u.prompt_token_count or 0) if u else 0
        out_tok = ((u.candidates_token_count or 0) + (u.thoughts_token_count or 0)) if u else 0
        usage = {
            "model": MODEL,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cost_micro_usd": (in_tok * PRICE_IN_PER_M + out_tok * PRICE_OUT_PER_M) // 1_000_000,
        }
        conn.execute(
            "INSERT INTO subject_matches (expected, detected, matches) VALUES (?, ?, ?)",
            (*key, int(result)),
        )
        conn.commit()
        log_call(conn, "text", None, usage)
    
    conn.close()
    _cache[key] = result
    return result