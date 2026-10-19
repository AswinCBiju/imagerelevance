import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

with open("../data/images/test.jpg", "rb") as f:
    img = f.read()

resp = client.models.generate_content(
    model=os.environ.get("GEMINI_VISION_MODEL", "gemini-2.5-flash"),
    contents=[
        types.Part.from_bytes(data=img, mime_type="image/jpeg"),
        "Describe this image in one sentence.",
    ],
)
print(resp.text)