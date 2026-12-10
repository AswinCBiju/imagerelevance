# BUILDLOG: AI usage log

## Where AI helped
- Used an AI assistant to plan the build in small steps, and to write the guard,
  retry and caching code. I reviewed and ran each step before committing.

## Where the AI or the model was wrong, and what I changed
- **Overconfident vision scores.** Gemini reported 0.9 confidence on a mildly
  blurry image. Fix: a scoring rubric in the prompt, plus a truly ambiguous
  image, which now gets 0.1 and is flagged.
- **Raw cosine is not a percentage.** Unrelated images still scored about
  0.71-0.75, so page similarity alone cannot reject unrelated matches.
- **Page similarity cannot separate near-identical cases.** A "coyote" post
  (0.782 vs a wolf photo) and a "wolves are dangerous" post (0.780 vs the same
  photos) scored almost the same, but one must be refused and one accepted.
- **Embeddings measure relatedness, not "is a kind of".** "dog" vs "golden
  retriever puppy" scored 0.885, only 0.015 above coyote vs wolf (0.870).
  Fix: a cheap yes/no model check for subject scores between 0.80 and 0.97,
  with answers cached in SQLite.
- **Free-tier limit (5 requests/minute).** A threshold sweep caused a 429.
  Fix: wait-and-retry on 429, and I removed the sweep.
- **Missing cost entries.** The eval script threw away embedding usage, so
  those calls were never logged. Fixed by storing post vectors and logging each
  embedding once.
  
## Prompt tuning moved the failures instead of removing them
- After tightening the extraction prompt, the wolf post was fixed but the deer
  post broke ("antler" extracted as the subject, so a deer photo was refused).
  Score stayed 22/24 (15/17 top-1, 7/7 correct refusals, 0 wrong suggestions).
- I stopped tuning the prompt because each round just changed which post
  failed, and further edits would be fitting the test set. Both failures are
  over-refusals (the guard failed safe). Likely real fix: give the yes/no
  check the post title, not just the extracted subject. Not done yet.
- I did not relabel the tulip post to make it pass.

## Hidden, unlogged embedding calls
- My cost log undercounted. The guard embedded subject text on every eval run
  and discarded the usage data, so those calls never reached `ai_calls`.
  Found while reading guard.py for the jobs work. Fix: store subject vectors
  in SQLite and log each embedding once. Added a jobs table (progress and
  failed counts) and a daily call/cost budget guard.

## API layout
- Split into three layers: `api.py` (HTTP only, maps errors to 404/422/429/502),
  `services.py` (logic), `db.py` (SQL). Bad input gives a validation error
  (422), unknown ids a 404, hitting the budget a 429, and a failing AI call a
  502, so the API shouldn't return a 500 for bad input.
- POST /posts upserts by title, so a retried request doesn't create duplicates.