import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import ValidationError
import time
from google.genai import errors


from app.schema import ImageTags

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
            time.sleep(base_delay * 2 ** attempt)

def tag_image(image_bytes: bytes, mime_type: str = "image/jpeg") -> ImageTags:
    resp = with_retries(lambda: client.models.generate_content(
        model=MODEL,
        contents=[types.Part.from_bytes(data=image_bytes, mime_type=mime_type), PROMPT],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ImageTags,
        ),
    ))
    # Never trust the model: validate even though we asked for a schema
    try:
        return ImageTags.model_validate_json(resp.text)
    except ValidationError as e:
        raise ValueError(f"Invalid model output: {e}") from e
    