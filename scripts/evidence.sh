#!/bin/bash
# Re-runs every proof command and prints the output. Needs the API running on port 8000.
B=localhost:8000
run() { echo; echo "### $1"; echo "\$ $2"; eval "$2"; echo; }

run "Probe 2: ranked suggestions for the red fox post" "curl -s -w '\n' $B/posts/1/images"
run "Probe 3: wolf forced onto the fox post" "curl -s -w '\n' -X POST $B/posts/1/check -H 'Content-Type: application/json' -d '{\"image\":\"gray_wolf1.jpg\"}'"
run "Probe 4: no suitable image (submarine post)" "curl -s -w '\n' -X POST $B/posts/33/suggestions"
run "Review: inspect" "curl -s -w '\n' $B/suggestions/1"
run "Review: reject after approve gives 409" "curl -s -w '\n%{http_code}\n' -X POST $B/suggestions/1/reject -H 'Content-Type: application/json' -d '{}'"
run "Clean 404" "curl -s -w '\n%{http_code}\n' $B/suggestions/999"
run "Clean 422" "curl -s -w '\n%{http_code}\n' -X POST $B/posts -H 'Content-Type: application/json' -d '{\"title\":\"\",\"body\":\"\"}'"
run "Jobs" "curl -s -w '\n' $B/jobs"
run "Costs (Probe 6)" "curl -s -w '\n' $B/costs"
run "Budget guard" "MAX_CALLS_PER_DAY=1 python3 -c 'from app.db import get_conn, check_budget; check_budget(get_conn())' 2>&1 | tail -1"
run "Flagged image (Probe 1)" "python3 -c \"import sqlite3;c=sqlite3.connect('data/app.db');print(c.execute('select status,count(*) from images group by status').fetchall())\""
run "Eval (Probe 5)" "python3 -m scripts.eval | tail -6"
run "Category rule: car forced onto the fox post" "curl -s -w '\n' -X POST $B/posts/1/check -H 'Content-Type: application/json' -d '{\"image\":\"car1.jpg\"}'"
run "Semantic matching, tables, indexes, migrations" "python3 -m scripts.proofs_extra"
run "Schema validation of model output" "grep -n 'class ImageTags\|model_validate_json' app/*.py"
run "Retries (503 backoff, 429 wait)" "grep -n '429\|503' app/vision.py"
run "Secrets: .env not tracked by git" "git ls-files | grep -x .env || echo '.env is not tracked'"
run "Retries (5xx backoff, 429 wait)" "sed -n 30,43p app/vision.py"