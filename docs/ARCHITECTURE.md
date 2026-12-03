# AXIOM Architecture

*(Product identity: **AXIOM — Understand the Why.**, previously known internally as Margin.)*

## Request flow

1. `POST /api/transcribe` (multipart, 1–2 images): `vision/images.py` validates the format, size and dimensions, fixes EXIF rotation and downsizes to 1600 px. `vision/transcriber.py` runs off the asyncio event loop via Starlette's `run_in_threadpool`, sends the images to Gemini or Claude with bounded backoff retry (`502`/`503`/`504` only, never `429`/`401`/`403`/`404`) and a *transcribe-only* prompt, strictly validates JSON booleans (`readable`, `crossed_out`), sanitises `notes` (`_sanitise_notes` drops maths/correction commentary), clamps confidences (`?` forces `<= 0.4`), and logs only safe metadata (`provider`, `status`, sanitized MIME type, byte size) on failures. Errors: 400 bad upload, 422 unreadable, 502 provider failure, 503 not configured.
2. The student reviews and edits the lines in the browser (AI-marked `crossed_out` lines display an untick confirmation notice). Confirmed lines count as confidence 1.0.
3. `POST /api/sessions`: `math_engine.diagnosis.diagnose()` builds a `Diagnosis`, and `tutor.session.Session.start()` writes the first tutor turns.
4. `POST /api/sessions/{id}/events`: `Session.handle()` processes `probe_answer | line | check_answer | hint | simpler | confused | explain | retry`.

## Math engine (`app/math_engine/`)

| File | Responsibility |
|---|---|
| `parsing.py` | Normalises OCR artefacts (unicode minus, ×, ², "∴", "Step 2:"), keeps `-(…)` as a product, maps every letter to a real Symbol, turns decimals into exact rationals. Recognises answer lines (`x = 2 or x = 3`, `x = ±3`, `x = 0 or x - 5 = 0`). |
| `equivalence.py` | `solution_set` (real `solveset`, which respects denominators), `lines_equivalent`, `is_solved_form`. Raises `Unverifiable` instead of guessing. |
| `misconceptions.py` | Walks the unevaluated tree of the previous line and yields "previous line with one wrong rule applied", plus evidence (the bracket, the term, a fill-in-the-blank version). |
| `diagnosis.py` | Chains steps, finds the first error, classifies it (`classify_step`), labels valid steps ("factorised", "divided both sides by 2"…), and decides the final status. |

### Classification order (`classify_step`)
1. Known wrong rules (most specific, conceptual)
2. Sign flip of a single term (*transposition* if the term crossed `=`, including `_transposition_combined` when the moved constant is combined into the other side)
3. Equation-level: answer that makes a denominator zero, wrong cross-multiplication, division by a common variable factor, opposite operations on the two sides, operation on one side only
4. Arithmetic slip: replace one number in the student's line with an unknown *k*, solve for *k*, and check that the line becomes valid
5. Root changes: missing ±, lost solution, gained solution
6. Otherwise `invalid_step` (unclassified)

When more than one explanation fits, the alternatives are recorded and confidence drops to *medium*.

## Tutor (`app/tutor/`)

`session.py` is the state machine (phases TUTORING, FINISHING, CHECK, DONE, HANDOFF; hint levels 1–5). `hints.py` holds the per-error ladders, built from the evidence and written in English and Hindi. `checks.py` generates seeded understanding checks with an answer key and a trap answer. The answer key and the probe's expected answers stay on the server; `public()` strips them.

## Frontend (`static/`)

Vanilla JS with no build step. `mathtext.js` converts typed or transcribed ASCII maths into LaTeX for KaTeX without reordering anything the student wrote. The notebook shows ✓ / ✗ / → marks, a red-pen circle on the first error, and green corrected lines.

## Why these choices

- **Solution-set equivalence** accepts any valid method and can't be fooled by a correct-looking line. It is exact, not sampled.
- **Bug library** classification gives *evidence* for each label instead of an LLM's opinion.
- **No SDKs** for the vision providers: two short REST calls, easy to read and to mock in tests.
- **In-memory sessions**: simplest thing that works for a single-instance prototype.
