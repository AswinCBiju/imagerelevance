from app.vision import tag_image

with open("data/images/ambiguous1.jpg", "rb") as f:
    tags, usage = tag_image(f.read())

print(tags.model_dump_json(indent=2))
print(usage)