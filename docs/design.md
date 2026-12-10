# Design Doc: AI Image Understanding & Content Matching Engine
 
## 1. Problem
 
Given a library of images and a set of blog posts, the system should understand what is in each image, tag it, and suggest the right image for each post based on meaning, not filenames or keywords. A post about red foxes should get the red-fox photo. A similar-looking wolf photo must be rejected, and if nothing is good enough the system must say "no confident match" instead of guessing.
 
The core value is avoiding wrong matches, not finding matches. The mismatch guard is the heart of the project.

### Categories (fixed list)
 
`animal`, `bird`, `plant`, `food`, `vehicle`, `building`, `landscape`, `person`, `technology`, `furniture`, `other`
 
Rule: only ever **add** categories, never rename or split one, because that would force re-tagging every image. `other` is the catch-all so odd images are not forced into the wrong box.

## Image corpus plan
 
Around 41 images from Unsplash / Pexels (license checked), kept small and committed or fetched by a download script.
 
| Category | Planned images | Notes |
|---|---|---|
| animal | 12 | Main test group: fox, wolf, dog, bear, deer. Deliberate near-misses (fox vs wolf vs dog) |
| bird | 5 | |
| plant | 5 | |
| food | 5 | |
| vehicle | 5 | |
| landscape | 5 | |
| building | 4 | |
 
Include at least one deliberately blurry or ambiguous image so a low-confidence flag can be demonstrated.

## Matching strategy
 
Two embedding streams meet at the ranking step:
 
1. **Images:** vision model produces tags + caption, then `embed("{subject}. {caption}")` is stored in `image_vectors`. The subject is included because captions can be generic, and the subject anchors the vector to the specific thing.
2. **Posts:** `embed(post text)` is stored in `post_vectors`. The post's expected subject and category are also extracted with a narrow LLM call using the same schema validation.
3. **Ranking:** cosine similarity between the post vector and every image vector, sorted descending. At ~40 images this is computed in application code, with no vector database needed.
Embedding settings: task type `SEMANTIC_SIMILARITY`, 768 dimensions, vectors normalized to length 1 so cosine similarity is a plain dot product. Vectors are stored as JSON text in SQLite.
 
Matching is by meaning, so "red fox", "Vulpes vulpes" and "wild fox species" should land close together.
 
## Mismatch guard rules
 
Checks run in order on the top-ranked candidate. The first failure rejects it with a human-readable reason.
 
1. **Low confidence:** image confidence is below `MIN_CONFIDENCE`, so reject with "image classification not confident enough".
2. **Category mismatch:** post category differs from image category, so reject with "category mismatch: expected X, detected Y".
3. **Subject mismatch:** same category but different specific subject (fox vs wolf), so reject with "subject mismatch: expected fox, detected wolf".
4. **Low similarity:** cosine similarity is below `MIN_SIMILARITY`, so reject with "similarity X below threshold Y".
If the top candidate fails, the next candidates are checked. If none pass, the response is **"no confident match"** with the collected reasons.
 
Thresholds (`MIN_CONFIDENCE`, `MIN_SIMILARITY`) are **not guessed**. They are chosen using the labeled eval set (section 9), and the chosen values and the precision they give are recorded in the README.
 
## Data model
 
| Table | Purpose | Key columns |
|---|---|---|
| `images` | One row per image | id, filename, status (pending / tagged / flagged / failed), created_at |
| `image_tags` | Validated vision output | image_id (unique), subject, category, attributes, caption, confidence |
| `image_vectors` | Subject + caption embeddings | image_id (unique), vector (JSON), model, dims |
| `posts` | Blog posts | id, title, body, expected_subject, expected_category |
| `post_vectors` | Post embeddings | post_id (unique), vector, model |
| `suggestions` | Guard decisions per post | id, post_id, image_id, similarity, decision (accepted / rejected), reason |
| `reviews` | Human approve / reject | suggestion_id, action, note, created_at |
| `jobs` | Batch job tracking | id, type, status, attempts, last_error, progress |
| `ai_calls` | Cost log, one row per vision or embedding call | id, kind (vision / embedding), model, image_id, input_tokens, output_tokens, cost_micro_usd (integer, 1 USD = 1,000,000), created_at |
 
Indexes: unique on `image_tags.image_id`, `image_vectors.image_id`, `post_vectors.post_id`; index on `suggestions.post_id`, `images.status`, `jobs.status`, `ai_calls.created_at`. Schema is created through migrations.
 
Database: SQLite to start (small corpus, light on RAM), with the schema kept portable to PostgreSQL.
 
## Architecture and layers
 
```
Images --(batch job)--> Vision Model --> {tags, caption, confidence} --> image_tags
                                  |  embed(caption) -----------------> image_vectors
Posts ----------------> embed(post text) --------------------------> post_vectors
 
GET /posts/{id}/images
  -> Similarity Ranking (image_vectors x post_vector)
  -> Mismatch Guard (confidence + category + subject + similarity)
  -> Suggested image (ranked, explained)  OR  "no confident match" + reasons
  -> Review API: approve / reject
```
 
Layers kept separate:
 
- **HTTP layer** (`app/api`): FastAPI routes, request validation, status codes.
- **Logic layer** (`app/services`): vision tagging, embedding, ranking, the guard (its own small module, testable alone).
- **Data layer** (`app/db`): models, queries, migrations.
- **Worker** (`app/jobs`): batch tagging and embedding with retries, progress, and cost logging.
## Evaluation
 
- Hand-label at least 10 posts, each with the one correct image.
- Eval script computes **top-1 precision**: share of posts whose first suggested image is the labeled correct one.
- Include posts with no suitable image to check the "no confident match" path.
- Sweep `MIN_SIMILARITY` and record precision vs. how often the system refuses, then pick the threshold from that.
- The precision number goes in the README and must match what the eval script prints.
## API surface
 
| Method | Path | Purpose |
|---|---|---|
| POST | `/jobs/tag-images` | Start the batch tagging job |
| GET | `/jobs/{id}` | Job progress, attempts, errors |
| GET | `/images` | List images with tags and status (filter by flagged) |
| POST | `/posts` | Create a post (embeds it) |
| GET | `/posts/{id}/images` | Ranked suggestions through the guard, with reasons |
| POST | `/suggestions/{id}/approve` | Approve a pairing |
| POST | `/suggestions/{id}/reject` | Reject a pairing |
| GET | `/suggestions/{id}` | Inspect why an image was selected or refused |
| GET | `/costs` | Cost log summary |
 
Bad input returns a clean 4xx with a JSON error, never a 500.
 
## AI cost and reliability notes
 
- One vision model and one embedding model (names in `.env`). Free tier only (Gemini API key from AI Studio).
- Every vision and embedding call writes an `ai_calls` row, with a simple budget guard that stops the batch if a call limit is hit.
- Rate-limit (429) errors are retried with backoff in the batch job.
- API keys live in `.env` only, never committed or logged.
## Open decisions
 
- Final values for `MIN_CONFIDENCE` and `MIN_SIMILARITY` (set from eval data).
- ~~SQLite vs PostgreSQL~~ Decided: SQLite, with schema applied through numbered files in `migrations/`.
- Exact vision and embedding model names (confirm current names in AI Studio).
- Subject comparison in the guard: exact string match fails ("dog" vs "Siberian Husky").
  Likely fix: compare subject embeddings against a subject threshold. Decide when building the guard.
## Final guard design (as built)
Rules run in order; the first failure rejects the candidate with a reason.
1. Image confidence >= 0.70 (otherwise flagged and never suggested)
2. Category equals the post's extracted category
3. Subject embedding similarity >= 0.80; at or above 0.97 accept; between,
   a cached yes/no model check decides
4. Post-to-image cosine similarity >= 0.75
`suggest()` tries the top 5 ranked candidates. If none pass, the result is
"no confident match" with one reason per rejected candidate.

Thresholds were tuned on the first 7 eval posts only. Post subject and
category come from a schema-validated Gemini extraction, cached in SQLite.
Suggestions are stored and reviewed through the API (approve / reject).
Non-goals: no frontend, no model comparison.
