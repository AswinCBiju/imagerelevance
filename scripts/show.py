from app.db import get_conn

conn = get_conn()
rows = conn.execute(
    """SELECT i.filename, i.status, t.subject, t.category, t.confidence
       FROM images i LEFT JOIN image_tags t ON t.image_id = i.id
       ORDER BY t.confidence"""
).fetchall()

for r in rows:
    print(f"{r['filename']:<20} {r['status']:<8} {str(r['subject']):<22} {str(r['category']):<10} {r['confidence']}")
print(len(rows), "images")