import sys

from app.db import all_vectors, get_conn, log_call, migrate
from app.embeddings import cosine, embed_text

migrate()
query = " ".join(sys.argv[1:]) or "red fox"
conn = get_conn()

qvec, usage = embed_text(query)
log_call(conn, "embedding", None, usage)

ranked = sorted(all_vectors(conn), key=lambda r: cosine(qvec, r["vector"]), reverse=True)
print(f'Query: "{query}"')
for r in ranked[:20]:
    print(f"{cosine(qvec, r['vector']):.3f}  {r['filename']:<18} {r['subject']} ({r['category']})")