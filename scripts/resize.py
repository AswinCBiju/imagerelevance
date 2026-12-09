from pathlib import Path
from PIL import Image

for f in sorted(Path("data/images").glob("*")):
    if f.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
        continue
    img = Image.open(f)
    img.thumbnail((800, 800))
    out = f.with_suffix(".jpg")
    img.convert("RGB").save(out, quality=85)
    if out != f:
        f.unlink()
    print("resized", out.name)