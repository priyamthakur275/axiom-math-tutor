# AXIOM — Understand the Why.

**AXIOM** *(formerly known internally as Margin)* is an AI maths tutor for Class 10. A student uploads a photo of a question and their handwritten attempt. AXIOM reads the working, checks **every step** exactly, circles the **first line where the reasoning broke**, and then helps the student repair that line themselves. It does not print the solution.

> **Demo video:** [Watch / download narrated walkthrough (`axiom-demo.mp4`, 2:24)](https://github.com/priyamthakur275/axiom-math-tutor/releases/download/v1.0.0/axiom-demo.mp4)
> **Live demo:** https://axiom-math-tutor.onrender.com (free hosting: the first visit after a quiet spell can take about a minute to wake up. The three demos and typed working run fully; photo reading is off on the public link so no API key is exposed. Run locally with a key to try photos.)
> **GitHub repository:** https://github.com/priyamthakur275/axiom-math-tutor (runs locally in 2 minutes)
> **Documentation:** [Architecture](docs/ARCHITECTURE.md) · [Requirements & QA](docs/REQUIREMENTS.md) · [Live Gemini validation](docs/LIVE_VALIDATION.md) · [Stage 2 walkthrough](docs/STAGE2_WALKTHROUGH.md)

![Scenario B: the tutor circles the broken line and adapts](docs/screenshots/scenario-b-arjun.png)

---

## The problem

When a student gets a question wrong, they rarely need the full answer. They need what a good teacher does: point at *one line* in the notebook and ask a question. Most AI tools ignore the attempt, print a perfect solution, and the student copies it and forgets.

## Why this approach is different

| Typical AI solver | AXIOM |
|---|---|
| Solves the question from scratch | Reads **the student's own lines** and checks each one |
| An LLM says "right/wrong" (and can be wrong) | **SymPy decides correctness**, exactly. The LLM only transcribes the photo |
| Prints the full solution | Points at the broken line and asks **one** question |
| Repeats or rephrases when the student is stuck | **Changes strategy**: probe → new explanation with a different example → fill-in-the-blank → one step, never the final answer |
| No idea *why* it's wrong | Names the misconception, backed by evidence (it rebuilds the student's wrong line from the previous one) |
| Done when the answer is shown | Done when a **fresh check question** is answered, and it recognises if the student falls into the same trap again |

One sentence: **the AI reads, the mathematics judges, the tutor teaches.**

## Features

- **Photo → editable transcription** using Gemini or Claude vision. The model copies mistakes exactly and reports a confidence score per line. Low-confidence lines are highlighted, and the student confirms or edits everything before any diagnosis. You can also type your working with no API key.
- **Step-by-step verification**: each line is checked for equivalence with the previous one (same solution set for equations, symbolic equality for expressions). Any valid route is accepted, not just a model solution.
- **Error localisation**: finds the *first* invalid step, and tells apart later lines that just *follow from* the mistake ("fix this one line and the rest fixes itself") from a *second, independent* mistake.
- **Misconception diagnosis** (18 error types): sign change across `=`, minus sign not distributed, only the first term multiplied, `(a+b)² = a²+b²`, adding fractions top+top/bottom+bottom, exponent rules, operating on one side only, opposite operations on the two sides, wrong cross-multiplication, **dividing by a variable and losing a root**, missing `±`, dropped/extra roots, answers that make a denominator zero, arithmetic slips. Each is labelled *careless* vs *conceptual*.
- **Adaptive hint ladder** (bounded state machine, see below), with checkable probe questions (choices or exact maths answers) and visuals (balance scale, area model for `(a+b)²`, number substitution).
- **Understanding check**: a fresh question on the same idea. It is a *transfer* question for students who fixed the mistake quickly and a *near* question with a rule reminder for students who struggled. If the student gives the answer the same misconception would produce, the tutor says exactly that.
- **English and Hindi (हिंदी)** tutoring. Switching language takes effect from the next tutor message.
- **Teacher view**: the full step table, the error classification with its evidence, learner signals and the strategy log. Useful for the Stage 2 walkthrough.
- Responsive (mobile works), keyboard accessible, KaTeX maths rendering, no build step.

## Architecture

```
 Photo(s) ──► vision/transcriber.py ──► editable lines ──► student confirms
 (Gemini or Claude: TRANSCRIBE ONLY)                              │
                                                                  ▼
            math_engine/  (SymPy, deterministic, no AI)
            parsing.py        text → SymPy, keeps the student's structure
            equivalence.py    same solution set? same value?
            misconceptions.py library of known wrong rules
            diagnosis.py      first error, carried-forward vs independent, classification
                                                                  │
                                                                  ▼
            tutor/
            hints.py          4-level hint ladder per error type (EN/HI)
            session.py        state machine: TUTORING → FINISHING → CHECK → DONE / HANDOFF
            checks.py         fresh understanding check + "trap" answer
                                                                  │
                                                                  ▼
            main.py (FastAPI)  ◄──►  static/ (HTML + CSS + vanilla JS + KaTeX)
```

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

### How the diagnosis works

1. **Parse** each line with `evaluate=False`, so `3(x+2)` stays a product. Misconception detection needs to see what the student started from.
2. **Check each step.** For equations, line *k* is valid when it has exactly the same real solution set as line *k-1*. That is the textbook definition of an equivalent equation, so unusual but valid routes pass. SymPy's `solveset` respects denominators, so extraneous roots are caught. For expressions the difference must simplify to `0`. **No numerical sampling is used to decide equivalence.**
3. **Explain the first invalid step.** We apply each *known wrong rule* to the previous line ourselves. If "previous line with the wrong rule applied" is equivalent to what the student wrote, that is the misconception, backed by evidence. Then come sign flips of individual terms, one-sided operations, root loss/gain and number-level arithmetic slips. If nothing matches, the step is honestly labelled *unclassified*.
4. **Confidence:** low handwriting confidence on the broken line, or more than one explanation fitting, lowers diagnosis confidence. The tutor then says it may have misread the line.

### Adaptive tutoring design

| Level | Strategy | Example (Arjun, `x² = 5x → x = 5`) |
|---|---|---|
| 1 | **point**: locate + one focused question | "You divided both sides by *x*. Is that always safe? What if *x = 0*?" (choice) |
| 2 | **probe**: a smaller checkable question | "What value of *x* makes *x* equal to 0?" |
| 3 | **concept**: different example + visual | "Here's a similar one: *y² = 3y*…" then "what do you factor out of *x² − 5x*?" |
| 4 | **scaffold**: their own line with one blank | `x² − 5x = 0 ⇒ x(□) = 0` |
| 5 | **show one step** (never the final answer) | "Line 2 should be `x(x − 5) = 0`. Now you take it from here." |
| — | **handoff** | Stops, says it won't hand over the answer, and suggests what to ask the teacher |

Transitions: a wrong probe answer or "another hint" moves up one level. **"Explain more simply" or "I'm confused" jumps to level 3**, because repeating a pointer that already failed doesn't help. **Repeating the same mistake** also jumps to the concept level and re-labels a "careless" slip as a misconception. **Making a different mistake** restarts at level 1 for the new error. Everything is bounded, with no infinite hint loops. The browser never receives the answer key.

## Installation

Requires Python 3.11+.

```bash
git clone https://github.com/priyamthakur275/axiom-math-tutor.git && cd axiom-math-tutor
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # optional: add GEMINI_API_KEY or ANTHROPIC_API_KEY for photo reading
uvicorn app.main:app --reload
```

Open http://localhost:8000.

### Environment variables

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` / `ANTHROPIC_API_KEY` | Enables photo reading. One is enough. |
| `VISION_PROVIDER` | `auto` (default), `gemini` or `anthropic` |
| `GEMINI_MODEL` / `ANTHROPIC_MODEL` | Model IDs. Defaults: `gemini-3.5-flash-lite` (Google's current stable Flash-Lite; `gemini-2.5-flash` is now limited to existing users) and `claude-sonnet-5-5` (latest active Sonnet model; `claude-sonnet-5` legacy active also works via override) |
| `MAX_UPLOAD_MB`, `VISION_TIMEOUT_SECONDS` | Limits |

Without a key, the header shows *"Photo reading off"*. Uploading then explains this and opens the typing screen. The demos and the whole diagnosis/tutoring pipeline still work, because they don't need an AI model.

## Tests

```bash
pip install -r requirements-dev.txt
pytest                         # 490 tests
ruff check app tests scripts
mypy app
```

### Live Vision API checks

`pytest` never calls a real API (provider tests use a mocked HTTP transport). Separately, **real Google Gemini (`gemini-3.5-flash-lite`) requests have succeeded across all four synthetic fixtures below AND across all eight genuine web-sourced handwriting sources (`A01`–`A08` private QA corpus: 12 live requests, `0` failures)** as well as **post-fix unmocked live Chrome browser E2E flows** on genuine handwritten notebook photographs (`A06` real sign-drop & mixed-fraction error + `A03` real crossed-out scribble safeguard, seen in the earlier run). An independent re-check of the logs also flagged one likely misread minus sign (`A04_p6`) that the student review screen is designed to catch; details for all synthetic, web-sourced and camera runs are in [docs/LIVE_VALIDATION.md](docs/LIVE_VALIDATION.md). **The owner's own phone photo of `Solve 3(x + 2) = 15` has also passed live:** Gemini read every line as written, AXIOM found the line 1 bracket mistake, and the browser run reached `DONE` with no edits needed. Live Anthropic testing was deliberately skipped (no paid Anthropic credits); that provider is covered by mocked tests only. With a key configured via `.env` or environment variable, validate across a handwritten photo or the 4 synthetic pages in `samples/` with one command:

```bash
# Google Gemini (default: gemini-3.5-flash-lite)
VISION_PROVIDER=gemini python scripts/live_vision_check.py samples/synthetic-distribution-error.png

# Anthropic Claude (default: claude-sonnet-5-5; override with ANTHROPIC_MODEL=claude-sonnet-5 if desired)
VISION_PROVIDER=anthropic python scripts/live_vision_check.py samples/synthetic-fractions-multistep.png
```

Included sample fixtures in `samples/`:
- `synthetic-distribution-error.png` — distribution bracket error
- `synthetic-fractions-multistep.png` — fractions and multi-step working
- `synthetic-crossed-out-correction.png` — crossed-out line followed by revised working
- `synthetic-unreadable-line.png` — smudged/unclear line for low-confidence & `?` handling

The tests cover parsing, 17 named error types (plus "unclassified") across linear equations, quadratics, rational equations, identities, fractions and exponents; valid alternative routes; carried-forward vs independent second errors; incomplete work; unreadable and low-confidence lines; the full Scenario A and B flows; repeated-error escalation; bounded handoff; a guarantee that hints don't reveal the final answer; wrong corrections never being accepted; an answer-key check for every understanding-check generator (each expected answer is re-verified by the engine); upload validation; missing credentials (503); vision API failure (502); both vision providers' request/response contracts via a mocked HTTP transport; and an adversarial and security suite (code-injection payloads, power towers, decompression bombs, oversized uploads, EXIF rotation, rate limits, session expiry, answer-key redaction). See [docs/AUDIT_REPORT.md](docs/AUDIT_REPORT.md) for what was found and fixed.

## Demo

On the home page, under **Try a demonstration**:

- **A · Riya — gets it quickly.** `5x − 7 = 3x + 9`; she moves −7 across without changing its sign. One hint, she fixes it, passes a *transfer* check.
- **B · Arjun — stays confused.** `x² = 5x`; he divides by *x* and loses *x = 0*. He misreads the first hint and says he's confused. The tutor switches to a new example, he makes progress, then drops a root again. The tutor targets that, and he falls into the trap on the check once before getting it.

These are **seeded, pre-transcribed** attempts, labelled as demos in the UI, so they are reproducible and need no API key. Everything after transcription (diagnosis, hints, checking each reply) runs live through the engine. A **demo script** button sends the next scripted student reply, and you can type anything else instead. Full recording plan: [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

### Live handwriting reading (real phone photo, real Gemini call, no mocking)

![AXIOM reading the owner's handwritten working live and circling line 1](docs/media/live-handwriting.gif)

Full clip: [docs/media/live-handwriting.mp4](docs/media/live-handwriting.mp4). The owner's own phone photo of `Solve: 3(x + 2) = 15` with a deliberate bracket mistake; recorded 4 Dec 2026 against `gemini-3.5-flash-lite`, with no edits on the review screen. **Honest note:** this was the third of three recording attempts. In the first two, Gemini read the slanted slash in the last line, `x = 13/3`, as `x = 13 ( 3`. Lines 1–3 and the line 1 diagnosis were unaffected, and the review screen is where a student would fix such a misread. Across all five live reads of this photo, the last line was read correctly 3 times.

## Screenshots

| Home | Scenario A: Riya, verified | Mobile, Hindi |
|---|---|---|
| ![](docs/screenshots/home.png) | ![](docs/screenshots/scenario-a-riya.png) | ![](docs/screenshots/mobile-hindi.png) |

| Unreadable line is refused, not guessed | Honest handoff, no answer given |
|---|---|
| ![](docs/screenshots/review-unreadable-line.png) | ![](docs/screenshots/handoff.png) |

## Changelog

- **Latest on `main`:** `_LEADING_NOISE` also strips question/instruction prefixes (`Q1.`, `Q)`, `Q:`, `Solve:`, `Simplify:`, `Evaluate:`, `Factorise:`) without disturbing variables like `q`, and doc/requirement consistency polish. **490 tests**.
- **Previously on `main` (`c0860f9`):** item-label stripping no longer removes bracketed variables, so `(x) + 3 = 7` keeps its `(x)` (labels are `a`–`w` only). 482 tests.
- **Previously (after `ef8f6a5`):** Validated live Google Gemini (`gemini-3.5-flash-lite`) against 8 genuine web-sourced handwriting sources (`A01`–`A08` private QA corpus; **web photos kept out of public repo/ZIPs**). Fixed real-world mixed-fraction parsing (`2 6/11`, `-2 6/11`, `1 1/15` parsed as `2 + 6/11` rather than `2 * 6/11`), stripped unparenthesized exercise/solution prefixes (`c)`, `Sol.`, `Sol:-`), and refined the mixed-fraction / label transcription prompt — verified by post-fix live Chrome E2E on genuine handwritten algebra (`476 tests`).
- **Previously merged (`5772941` / `ef8f6a5`):** Added bounded exponential-backoff retry (`0.4s`, `0.8s`, max 2 retries) for transient upstream `502`/`503`/`504` gateway errors (never retrying `429`/`401`/`403`/`404`/`500` or wasting quota); re-verified all 4 synthetic fixtures + unmocked live Gemini browser flows (459 tests).
- **Previously on `main` (after v1.0.0):** Live-Gemini review safeguards: sanitised transcription `notes` and updated prompt to block mistake/answer leaks (`_sanitise_notes`), and highlighted AI-marked `crossed_out` lines with an untick confirmation notice in the Review UI (plus updated prompt for smudged vs crossed-out handwriting). 451 tests.
- **Previously merged after v1.0.0:** QA hardening v2.1 (strict provider-response validation, metadata-only error logging, equation repairs accepted during probes, non-blocking transcription); **LV-1** fix: a term moved across `=` without changing sign and combined in the same step is no longer misreported as an arithmetic slip with the hint "your method is right"; **LV-2** fix: `scripts/live_vision_check.py` no longer crashes without a terminal after a successful live call; Teacher-view step table is keyboard-focusable (axe). 438 tests. Live photo transcription was unverified at that point (see below).
- **v1.0.0:** first submission.

## Known limitations

- Supports **one-variable** equations (linear, quadratic, simple rational) and expressions (expansion, identities, fractions, exponents). Pairs of linear equations, inequalities, trigonometry, geometry and word problems are not diagnosed. The app says so instead of guessing.
- Handwriting accuracy depends on the vision model. On one real web photo (`A04_p6`), Gemini most likely misread a minus sign, which would make correct work look wrong unless the student fixes it on the review screen. Live Gemini calls have succeeded on all 4 synthetic fixtures, on genuine web-sourced community/school handwriting photos (`A01`–`A08` private QA corpus, including real mixed-fraction mistakes and scribbled cross-outs in Chrome E2E), and on the owner's own phone-camera photo of `Solve 3(x + 2) = 15` (all 4 handwritten lines read faithfully and diagnosed through to `DONE`); Anthropic is checked against mocked responses only. Across both synthetic and web photos, underline marks or large diagonal loops can occasionally invert `crossed_out`; the review screen highlights AI-crossed lines so the student must confirm them. The confirm-and-edit screen is the safeguard either way.
- Equivalent solution sets prove each line is *true*, not that the *method* was sound (jumping straight to `x = 8` is accepted). The understanding check is what tests the method.
- The misconception library is finite. Unmatched invalid steps are reported as *unclassified* with a generic (but still non-revealing) ladder.
- When a student moves a term across `=` without changing its sign **and** combines it in the same line (`4x - 8 = 12` → `4x = 4`), the moved term is no longer visible, so AXIOM reports the sign misconception with *medium* confidence and keeps "arithmetic slip" as the recorded alternative.
- Dividing only the first term of a side (`2x + 4 = 10` → `x + 4 = 5`) is not yet its own misconception; it is reported as an arithmetic slip.
- Free-text explanations are not graded (no LLM judges reasoning). The tutor asks the student to show it in maths.
- Sessions live in memory (single-instance prototype). A restart clears them.
- Hindi strings were written for this prototype and have not been reviewed by a native-speaking teacher.

## Security and privacy

- **No `eval` on student input:** SymPy's parser uses Python `eval`, so lines are whitelisted first (digits, operators, brackets, single-letter variables, `sqrt`, `pi`) and parsed with an empty `__builtins__`. Size, exponent and degree limits prevent hangs.
- **Photos:** processed in memory, re-encoded (strips EXIF/GPS), sent once to the configured provider, never stored or logged. The upload card names the provider. Pixel-count and byte limits are checked before decoding.
- **Sessions:** 128-bit random IDs; they hold maths lines only, no names; they expire after 3 hours. The answer key never reaches the browser until the lesson ends.
- **HTTP:** strict Content-Security-Policy (no inline scripts, no eval), `nosniff`, `no-referrer`, `no-store` on API responses, per-client rate limits, no stack traces in responses. API keys come from environment variables only; the Gemini key goes in a header, never in the URL.

## Deployment

`render.yaml` is included (Render free tier: `pip install -r requirements.txt`, `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, set `GEMINI_API_KEY` as a secret). Deployed (free plan, no API key, demos and typed working only) at https://axiom-math-tutor.onrender.com.

## Attribution

- **Open source:** [SymPy](https://www.sympy.org) (BSD) for symbolic maths; [FastAPI](https://fastapi.tiangolo.com) (MIT), [Uvicorn](https://www.uvicorn.org) (BSD), [Pydantic](https://docs.pydantic.dev) (MIT), [httpx](https://www.python-httpx.org) (BSD), [Pillow](https://python-pillow.org) (MIT-CMU); [KaTeX](https://katex.org) (MIT, vendored in `static/vendor/katex`); fonts Fraunces, Inter, Caveat and Noto Sans Devanagari (SIL OFL, via Fontsource); pytest, ruff, mypy for development.
- **AI models at runtime:** Google Gemini or Anthropic Claude, for transcription only.
- The "bug library" idea (diagnosing a mistake by reproducing it with a known wrong rule) comes from classic intelligent-tutoring research. No code was copied from existing projects.

MIT licence.
