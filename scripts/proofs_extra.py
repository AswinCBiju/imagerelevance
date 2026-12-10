import sqlite3

from app.embeddings import cosine
from app.guard import _vec

print("Semantic matching (cosine of subject embeddings):")
for a, b in [("red fox", "Vulpes vulpes"), ("red fox", "wild fox species"), ("red fox", "pickup truck")]:
    print(f"  {a!r} vs {b!r}: {cosine(_vec(a), _vec(b)):.3f}")

c = sqlite3.connect("data/app.db")
print("\nTables:", [r[0] for r in c.execute(
    "select name from sqlite_master where type='table' and name not like 'sqlite_%' order by name")])
print("Indexes:", [r[0] for r in c.execute(
    "select name from sqlite_master where type='index' and name not like 'sqlite_%' order by name")])
print("Migrations applied:", [r[0] for r in c.execute("select name from schema_migrations order by name")])