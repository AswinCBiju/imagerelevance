from app.db import get_conn, migrate

migrate()
conn = get_conn()
row = conn.execute(
    """SELECT COUNT(*) AS calls, COALESCE(SUM(input_tokens),0) AS inp,
              COALESCE(SUM(output_tokens),0) AS outp, COALESCE(SUM(cost_micro_usd),0) AS cost
       FROM ai_calls"""
).fetchone()
print(f"{row['calls']} calls | {row['inp']} in tokens | {row['outp']} out tokens | ${row['cost'] / 1_000_000:.6f} estimated")