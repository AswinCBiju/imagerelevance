from app.db import get_conn, migrate

migrate()
conn = get_conn()
for r in conn.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT 10"):
    print(dict(r))