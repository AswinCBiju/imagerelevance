# EVIDENCE

One proof per requirement from the capstone brief.

## Eval: top-1 precision (Probe 5)
Command: `python3 -m scripts.eval`
```
Overall: 24/24 correct
Top-1 precision (posts with a right answer): 17/17 = 100.0%
Correct refusals (posts with no right answer): 7/7
Wrong suggestions shown to a user: 0
```

## Low-confidence image flagged, not guessed (Probe 1)
Command: `python3 -c "import sqlite3;c=sqlite3.connect('data/app.db');print(c.execute('select status,count(*) from images group by status').fetchall())"`
```
[('flagged', 1), ('tagged', 42)]
```

## Cost log (Probe 6)
Command: `python3 -m scripts.costs`
```
148 calls | 45818 in tokens | 7660 out tokens | $0.032486 estimated
```

## TODO (filled in later sessions)
- Guard rejects wolf on fox post with category-mismatch explanation (Probe 3)
- No-match post returns reasons (Probe 4)
- Ranked suggestions via API (Probe 2)
- Review workflow, jobs, validation errors

## Budget guard
Command: `MAX_CALLS_PER_DAY=1 python3 -c "from app.db import get_conn, check_budget; check_budget(get_conn())"`
```
app.db.BudgetExceeded: daily call limit reached (238/1)
```
## Jobs table
Command: `python3 -m scripts.jobs`
```
{'id': 1, 'kind': 'tag_images', 'status': 'done', 'total': 0, 'done': 0, 'failed': 0, 'error': None, 'started_at': '2026-12-09 13:23:22', 'finished_at': '2026-12-09 13:23:22'}
```