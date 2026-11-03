from google.genai import types
from pydantic import BaseModel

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
    if key not in _cache:
        resp = with_retries(lambda: client.models.generate_content(
            model=MODEL,
            contents=PROMPT.format(expected=expected, detected=detected),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=SubjectMatch,
            ),
        ))
        _cache[key] = SubjectMatch.model_validate_json(resp.text).matches
    return _cache[key]