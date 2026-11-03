import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from app.schema import ImageTags

# Estimated prices in micro-USD per 1M tokens. Verify on Google's pricing page.
# The free tier charges $0, but we log the estimate so the cost habit is real.
PRICE_IN_PER_M = 300_000
PRICE_OUT_PER_M = 2_500_000

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = os.environ.get("GEMINI_VISION_MODEL", "gemini-2.5-flash")

PROMPT = """Analyze this image and return JSON with these fields:
- subject: the specific main subject (e.g. "red fox", "gray wolf", "golden retriever")
- category: one of the allowed categories. Use "other" if none fit.
- attributes: 3 to 6 short descriptive phrases
- caption: one sentence describing the image
- confidence: your honest 0.0 to 1.0 certainty about the subject and category.
  Use a low value if the image is blurry, ambiguous, or you are unsure.
"""


def with_retries(fn, attempts=4, base_delay=2):
    for attempt in range(attempts):
        try:
            return fn()
        except errors.ServerError:
            if attempt == attempts - 1:
                raise
            time.sleep(base_delay * 2 ** attempt)  # 2s, 4s, 8s
        except errors.ClientError as e:
            # 429 = per-minute quota; wait out the window, then try again
            if e.code != 429 or attempt == attempts - 1:
                raise
            time.sleep(60)
    raise RuntimeError("with_retries ran out of attempts")


def tag_image(image_bytes: bytes, mime_type: str = "image/jpeg") -> tuple[ImageTags, dict]:
    resp = with_retries(lambda: client.models.generate_content(
        model=MODEL,
        contents=[types.Part.from_bytes(data=image_bytes, mime_type=mime_type), PROMPT],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ImageTags,
        ),
    ))

    u = resp.usage_metadata
    in_tok = (u.prompt_token_count or 0) if u else 0
    # Reasoning ("thinking") tokens are billed as output tokens
    out_tok = ((u.candidates_token_count or 0) + (u.thoughts_token_count or 0)) if u else 0
    usage = {
        "model": MODEL,
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "cost_micro_usd": (in_tok * PRICE_IN_PER_M + out_tok * PRICE_OUT_PER_M) // 1_000_000,
    }

    # Never trust the model: validate even though we asked for a schema
    try:
        return ImageTags.model_validate_json(resp.text or ""), usage
    except ValidationError as e:
        raise ValueError(f"Invalid model output: {e}") from e