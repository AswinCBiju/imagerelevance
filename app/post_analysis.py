from google.genai import types
from pydantic import BaseModel

from app.schema import Category
from app.vision import MODEL, PRICE_IN_PER_M, PRICE_OUT_PER_M, client, with_retries


class PostAnalysis(BaseModel):
    subject: str
    category: Category


PROMPT = """Read this blog post and say what single main thing a photo
illustrating it should show.

Title: {title}
Body: {body}

subject: the thing a photo illustrating this post would show, as the
shortest noun phrase that names it (for example "red fox", "pizza",
"volcano"). Name only the thing itself, in singular form and lowercase
(write "owl", not "Owls"). Leave out words about a group, a part or the
angle of the post: write "elephant", not "elephant herd"; "apple", not
"apple seeds".
category: the best matching category for that subject.
"""


def analyze_post(title: str, body: str) -> tuple[PostAnalysis, dict]:
    resp = with_retries(lambda: client.models.generate_content(
        model=MODEL,
        contents=PROMPT.format(title=title, body=body),
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=PostAnalysis,
        ),
    ))
    result = PostAnalysis.model_validate_json(resp.text or "")

    u = resp.usage_metadata
    in_tok = (u.prompt_token_count or 0) if u else 0
    out_tok = ((u.candidates_token_count or 0) + (u.thoughts_token_count or 0)) if u else 0
    usage = {
        "model": MODEL,
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "cost_micro_usd": (in_tok * PRICE_IN_PER_M + out_tok * PRICE_OUT_PER_M) // 1_000_000,
    }
    return result, usage