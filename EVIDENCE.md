# EVIDENCE
One proof per requirement from the capstone brief.

### Flagged image (Probe 1)
Command: low-confidence image and tag coverage

```
[('blurry3.jpg', 'abstract light blurs', 0.1)]
40 of 40 images have valid tags
```

### Probe 2: ranked suggestions for the red fox post
`$ curl -s -w '\n' localhost:8000/posts/1/images`
{"post_id":1,"expected_subject":"red fox","expected_category":"animal","decision":"match","image":"red_fox1.jpg","similarity":0.872,"reasons":[],"ranking":[{"image":"red_fox1.jpg","subject":"red fox","similarity":0.872},{"image":"red_fox3.jpg","subject":"red fox","similarity":0.86},{"image":"arctic_fox1.jpg","subject":"arctic fox","similarity":0.829},{"image":"red_fox2.jpg","subject":"red fox","similarity":0.821},{"image":"gray_wolf3.jpg","subject":"gray wolf","similarity":0.78}]}


### Probe 3: wolf forced onto the fox post
Note: fox and wolf are both tagged `animal`, so this is caught by the subject
rule. The category rule is shown separately below (car forced onto the fox post).

`$ curl -s -w '\n' -X POST localhost:8000/posts/1/check -H 'Content-Type: application/json' -d '{"image":"gray_wolf1.jpg"}'`
{"post_id":1,"image":"gray_wolf1.jpg","expected_subject":"red fox","detected_subject":"gray wolf","similarity":0.755,"decision":"rejected","reason":"subject mismatch: expected red fox, detected gray wolf (confirmed by model)"}


### Probe 4: no suitable image (submarine post)
`$ curl -s -w '\n' -X POST localhost:8000/posts/33/suggestions`
{"id":3,"post_id":33,"decision":"no_confident_match","image_filename":null,"similarity":null,"reasons":["screenshot1.jpg: category mismatch: expected vehicle, detected technology","sushi1.jpg: category mismatch: expected vehicle, detected food","blurry1.jpg: category mismatch: expected vehicle, detected other","tulip1.jpg: category mismatch: expected vehicle, detected plant","cropped1.jpg: category mismatch: expected vehicle, detected other"],"ranking":[{"image":"screenshot1.jpg","subject":"terminal session","similarity":0.737},{"image":"sushi1.jpg","subject":"sushi roll","similarity":0.731},{"image":"blurry1.jpg","subject":"Abstract bokeh lights","similarity":0.727},{"image":"tulip1.jpg","subject":"tulips","similarity":0.726},{"image":"cropped1.jpg","subject":"book page with magnifying glass","similarity":0.724}],"status":"pending","review_note":null,"created_at":"2026-12-10 15:50:19","reviewed_at":null}


### Review: inspect
`$ curl -s -w '\n' localhost:8000/suggestions/1`
{"id":1,"post_id":1,"decision":"match","image_filename":"red_fox1.jpg","similarity":0.872,"reasons":[],"ranking":[{"image":"red_fox1.jpg","subject":"red fox","similarity":0.872},{"image":"red_fox3.jpg","subject":"red fox","similarity":0.86},{"image":"arctic_fox1.jpg","subject":"arctic fox","similarity":0.829},{"image":"red_fox2.jpg","subject":"red fox","similarity":0.821},{"image":"gray_wolf3.jpg","subject":"gray wolf","similarity":0.78}],"status":"approved","review_note":"looks right","created_at":"2026-12-10 12:19:17","reviewed_at":"2026-12-10 12:19:47"}


### Review: reject after approve gives 409
`$ curl -s -w '\n%{http_code}\n' -X POST localhost:8000/suggestions/1/reject -H 'Content-Type: application/json' -d '{}'`
{"detail":"suggestion already approved"}
409


### Clean 404
`$ curl -s -w '\n%{http_code}\n' localhost:8000/suggestions/999`
{"detail":"suggestion 999 not found"}
404


### Clean 422
`$ curl -s -w '\n%{http_code}\n' -X POST localhost:8000/posts -H 'Content-Type: application/json' -d '{"title":"","body":""}'`
{"detail":[{"type":"string_too_short","loc":["body","title"],"msg":"String should have at least 1 character","input":"","ctx":{"min_length":1}},{"type":"string_too_short","loc":["body","body"],"msg":"String should have at least 1 character","input":"","ctx":{"min_length":1}}]}
422


### Jobs
Note: the 40 images were tagged before the jobs table existed. This row comes
from a later run where nothing was left to tag, so it shows the table and
status tracking work, not a long run's progress counts.

`$ curl -s -w '\n' localhost:8000/jobs`
[{"id":1,"kind":"tag_images","status":"done","total":0,"done":0,"failed":0,"error":null,"started_at":"2026-12-09 13:23:22","finished_at":"2026-12-09 13:23:22"}]


### Costs (Probe 6)
`$ curl -s -w '\n' localhost:8000/costs`
{"by_kind":[{"kind":"embedding","calls":117,"input_tokens":2402,"output_tokens":0,"cost_micro_usd":308},{"kind":"text","calls":121,"input_tokens":14745,"output_tokens":2599,"cost_micro_usd":10870},{"kind":"vision","calls":40,"input_tokens":39904,"output_tokens":6591,"cost_micro_usd":28436}],"total_calls":278,"total_cost_micro_usd":39614}


### Budget guard
`$ MAX_CALLS_PER_DAY=1 python3 -c 'from app.db import get_conn, check_budget; check_budget(get_conn())' 2>&1 | tail -1`
app.db.BudgetExceeded: daily call limit reached (3/1)


### Eval (Probe 5)
`$ python3 -m scripts.eval | tail -6`

Overall: 22/24 correct
Top-1 precision (posts with a right answer): 15/17 = 88.2%
Correct refusals (posts with no right answer): 7/7
Wrong suggestions shown to a user: 0



### Category rule: car forced onto the fox post
`$ curl -s -w '\n' -X POST localhost:8000/posts/1/check -H 'Content-Type: application/json' -d '{"image":"car1.jpg"}'`
{"post_id":1,"image":"car1.jpg","expected_subject":"red fox","detected_subject":"Honda Civic sedan","similarity":0.7,"decision":"rejected","reason":"category mismatch: expected animal, detected vehicle"}


### Semantic matching, tables, indexes, migrations
`$ python3 -m scripts.proofs_extra`
Semantic matching (cosine of subject embeddings):
  'red fox' vs 'Vulpes vulpes': 0.926
  'red fox' vs 'wild fox species': 0.924
  'red fox' vs 'pickup truck': 0.773

Tables: ['ai_calls', 'image_tags', 'image_vectors', 'images', 'jobs', 'post_analysis', 'post_vectors', 'posts', 'schema_migrations', 'subject_matches', 'suggestions', 'text_vectors']
Indexes: ['idx_ai_calls_created', 'idx_images_status', 'idx_suggestions_post', 'idx_suggestions_status']
Migrations applied: ['001_init.sql', '002_ai_calls.sql', '003_image_vectors.sql', '004_posts.sql', '005_subject_matches.sql', '006_post_analysis.sql', '007_jobs_and_text_vectors.sql', '008_suggestions.sql']


### Schema validation of model output
`$ grep -n 'class ImageTags\|model_validate_json' app/*.py`
app/post_analysis.py:38:    result = PostAnalysis.model_validate_json(resp.text or "")
app/schema.py:18:class ImageTags(BaseModel):
app/subject_match.py:44:        result = SubjectMatch.model_validate_json(resp.text or "").matches
app/vision.py:69:        return ImageTags.model_validate_json(resp.text or ""), usage


### Retries (5xx backoff, 429 wait)
Command: `sed -n 30,43p app/vision.py`
```
def with_retries(fn, attempts=4, base_delay=2):
    for attempt in range(attempts):
        try:
            return fn()
        except errors.ServerError:
            if attempt == attempts - 1:
                raise
            time.sleep(base_delay * 2 ** attempt)  # 2s, 4s, 8s
        except errors.ClientError as e:
            # 429 = per-minute quota; wait out the window, then try again
            if e.code != 429 or attempt == attempts - 1:
                raise
            time.sleep(60)
    raise RuntimeError("with_retries ran out of attempts")
```
Note: the 429 path was hit for real during development (a threshold sweep
exceeded the free-tier limit), which is why the 60-second wait exists.


### Secrets: .env not tracked by git
`$ git ls-files | grep -x .env || echo '.env is not tracked'`
.env is not tracked

