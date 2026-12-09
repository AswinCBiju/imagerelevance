# AI Image Understanding & Content Matching Engine

FlyRank internship capstone (backend track). Given a blog post, the system
suggests the right image from a library, or says **"no confident match"**
with reasons. A red-fox post gets the red-fox photo, never the wolf.

The core of the project is the **mismatch guard**: a safety layer that
decides whether the best-ranked image is actually good enough, and refuses
with an explanation when it isn't.

**Status:** core pipeline and evaluation are done. The review API, jobs
table and Docker setup are still in progress (see Roadmap).

## Results (current eval set)

Run `python3 -m scripts.eval`. Corpus: 43 images. Eval set: 24 posts
(17 with a correct image, 7 with no correct image).

| Metric | Result |
|---|---|
| Top-1 precision (posts with a right answer) | 17/17 (100%) |
| Correct refusals (posts with no right answer) | 7/7 |
| Wrong suggestions shown to a user | 0 |
| Images flagged as low confidence | 1 |

These numbers need honest context: see [Limitations](#limitations).

## How it works

```
Images --(tag_all)--> Gemini vision --> validated tags + confidence --> SQLite
                                    |
                       embed(subject + caption) (embed_all)
                                    v
                              image_vectors

Post text --> embed(post text) --> post_vectors (cached)
                                    |
              rank images by cosine similarity
                                    v
                               MISMATCH GUARD
        1. image confidence >= 0.7
        2. category matches (when the post's category is known)
        3. subject check (embedding similarity, then a model yes/no)
        4. page similarity >= 0.75
                                    v
        suggested image + reasons   OR   "no confident match" + reasons
```

### The guard, in detail

Rules run in order, and the first failure rejects the candidate with a
readable reason. `suggest()` tries the top-ranked candidates in turn.

| Setting | Value | Meaning |
|---|---|---|
| `MIN_CONFIDENCE` | 0.70 | Images tagged below this are never suggested |
| `MIN_SIMILARITY` | 0.75 | Post-to-image cosine similarity floor |
| `MIN_SUBJECT_SIM` | 0.80 | Expected vs detected subject below this: reject without asking the model |
| `SUBJECT_AUTO_ACCEPT` | 0.97 | At or above this: accept without asking the model |

Between 0.80 and 0.97 the subject pair is judged by a small yes/no Gemini
call (`subject_matches`), and the answer is cached in SQLite.

**Why not embeddings alone?** Embeddings measure *relatedness*, not
"is a kind of". "dog" vs "golden retriever puppy" scored 0.885, only 0.015
above "coyote" vs "gray wolf" (0.870), yet the first should be accepted and
the second refused. The yes/no check fixes this.

### Other design points

- **Structured vision output.** Every Gemini response is validated against a
  Pydantic schema (`ImageTags`). Invalid output is never trusted.
- **Low-confidence flagging.** Confidence below 0.7 marks the image
  `flagged` instead of accepting it. The prompt contains a scoring rubric,
  because unprompted Gemini reported 0.9 on a mildly blurry image.
- **Retries.** 503 errors retry with backoff; 429 (free-tier limit) waits 60 s.
- **Resumable batch tagging.** `tag_all` skips images already done.
- **Cost tracking.** Every vision, embedding and text call is logged in
  `ai_calls` with tokens and cost in integer micro-USD.
- **Caching.** Post vectors and subject-match answers are stored in SQLite,
  so repeat runs make no new API calls.

## Stack ($0, no credit card)

Python 3.12, SQLite, Pydantic, Gemini free tier
(`gemini-2.5-flash` for vision/text, `gemini-embedding-001`, 768 dimensions,
`SEMANTIC_SIMILARITY` task type). Free tier limit: 5 requests/minute.

## Setup

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then put your key in .env: GEMINI_API_KEY=...
```

Get a free key at Google AI Studio (no card needed).

## Run

```
python3 -m scripts.tag_all       # vision: tag every image (resumable)
python3 -m scripts.embed_all     # embed image tags into vectors
python3 -m scripts.eval          # run the guard over data/posts.json
python3 -m scripts.costs         # show the cost log summary
python3 -m scripts.show          # print stored tags per image
```

Tagging 43 images takes several minutes because of the 5 requests/minute
limit. The database is created automatically in `data/app.db`.

## Project layout

```
app/          db.py, vision.py, embeddings.py, guard.py,
              subject_match.py, schema.py, post_analysis.py
scripts/      batch and evaluation scripts
migrations/   numbered SQL files, applied in order
data/         images/ (with CREDITS.md), posts.json (eval set)
docs/         design.md
```

## Roadmap

- [x] Validated vision tagging with low-confidence flagging
- [x] Embeddings, ranking, mismatch guard with explanations
- [x] Cost logging per call
- [x] Labeled eval set with precision reporting
- [ ] Use model-extracted post subject/category in the guard
- [ ] Jobs table with progress and a call-budget guard
- [ ] FastAPI review API (approve / reject / inspect)
- [ ] Docker setup (`docker compose up`)

## Limitations

- **Small eval set.** 24 posts is enough to show behavior, not to prove
  reliability. 100% on this set does not mean 100% in general.
- **Thresholds were tuned on the first 7 posts.** The 17 posts added later
  were not used for tuning, so they are the more honest evidence.
- **Some accepts are close to the line.** For example the bicycle (0.763)
  and motorcycle (0.759) matches sit near the 0.75 floor.
- **Raw cosine is not a percentage.** Unrelated images still score about
  0.71 to 0.75, so a similarity floor alone cannot reject unrelated matches.
- **Hand-typed labels.** `expected_subject` in `data/posts.json` is typed by
  hand for now. A validated Gemini extraction exists but is not yet used by
  the guard.
- **Category check not active yet.** It needs the post's category, which
  comes from the extraction step above.
- **Single vision model, small corpus (43 images).** Results may differ with
  other models or larger libraries.
- **Free-tier rate limits** make batch runs slow.

## Images

Photos from Unsplash and Pexels, resized to 800 px. See
`data/images/CREDITS.md`.

## AI usage

See `BUILDLOG.md` for where AI tools helped, where they were wrong, and what
I changed. Proofs for each requirement are in `EVIDENCE.md`.