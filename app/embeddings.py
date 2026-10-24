import math
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

from app.vision import with_retries

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
EMBED_MODEL = os.environ.get("GEMINI_EMBED_MODEL", "gemini-embedding-001")
DIMS = 768

# Estimated micro-USD per 1M tokens. Verify on Google's pricing page.
PRICE_PER_M = 150_000


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vec))
    return [x / norm for x in vec]


def embed_text(text: str) -> tuple[list[float], dict]:
    resp = with_retries(lambda: client.models.embed_content(
        model=EMBED_MODEL,
        contents=text,
        config=types.EmbedContentConfig(
            task_type="SEMANTIC_SIMILARITY",
            output_dimensionality=DIMS,
        ),
    ))
    vec = _normalize(list(resp.embeddings[0].values))

    # The embed API doesn't report token counts, so estimate (~4 chars per token)
    tokens = max(1, len(text) // 4)
    usage = {
        "model": EMBED_MODEL,
        "input_tokens": tokens,
        "output_tokens": 0,
        "cost_micro_usd": tokens * PRICE_PER_M // 1_000_000,
    }
    return vec, usage


def cosine(a: list[float], b: list[float]) -> float:
    # Vectors are normalized, so the dot product is the cosine similarity
    return sum(x * y for x, y in zip(a, b))