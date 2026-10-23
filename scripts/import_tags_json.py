import json
from pathlib import Path

from app.db import get_conn, migrate, save_result

migrate()
data = json.loads(Path("data/tags.json").read_text())

conn = get_conn()
for filename, entry in data.items():
    save_result(
        conn,
        filename,
        entry["status"],
        tags=entry.get("tags"),
        error=entry.get("error"),
    )
conn.close()
print(f"imported {len(data)} images")