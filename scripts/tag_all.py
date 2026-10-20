import json
import mimetypes
import time
from pathlib import Path

from app.vision import tag_image

IMAGE_DIR = Path("data/images")
OUT = Path("data/tags.json")
FLAG_BELOW = 0.7  # temporary; we'll tune this from eval data later
EXTS = {".jpg", ".jpeg", ".png", ".webp"}

def main():
    results = json.loads(OUT.read_text()) if OUT.exists() else {}
    files = sorted(p for p in IMAGE_DIR.iterdir() if p.suffix.lower() in EXTS)

    for p in files:
        # Resumable: skip images that already succeeded
        if p.name in results and results[p.name]["status"] != "failed":
            print("skip", p.name)
            continue

        mime = mimetypes.guess_type(p)[0] or "image/jpeg"
        try:
            tags = tag_image(p.read_bytes(), mime)
            status = "flagged" if tags.confidence < FLAG_BELOW else "tagged"
            results[p.name] = {"status": status, "tags": tags.model_dump(mode="json")}
        except Exception as e:
            results[p.name] = {"status": "failed", "error": str(e)}

        OUT.write_text(json.dumps(results, indent=2))  # save after every image
        print(p.name, "->", results[p.name]["status"])
        time.sleep(4)  # stay under free-tier rate limits


if __name__ == "__main__":
    main()