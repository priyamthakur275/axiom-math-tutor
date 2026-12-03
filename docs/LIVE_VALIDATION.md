# Live vision validation (Google Gemini)

**What this is:** a record of the **real external Gemini API calls** made against AXIOM on 3 December 2026. It is kept separate from the automated test suite, which only uses mocked HTTP replies.
**Source of every statement below:** the owner's local run logs (`live_gemini_probe.log`, `live_gemini_all4.log`, `live_gemini_post_fix.log`, `live_browser_e2e.json`, `uvicorn_live_gemini.log`), read and checked on 3 Dec 2026. All five files contain **0 API-key matches**. The logs themselves are not committed.
**Times** are UTC (IST = UTC + 5:30). **Provider / model:** `gemini` / `gemini-3.5-flash-lite`, via `scripts/live_vision_check.py` and the running app.

> All four images are **synthetic** (Pillow-rendered, handwriting-style fonts) from `samples/`. **No genuine camera-photographed handwritten page has been processed yet.** See "What is still not proven".

## 1. Command-line runs (real API calls)

| Fixture | Run (UTC) | Result | What Gemini returned (after AXIOM's validation) | Engine diagnosis |
|---|---|---|---|---|
| `synthetic-distribution-error.png` | probe, 13:52 | ✅ 200 | `3x + 2 = 21` · `3x = 19` · `x = 19/3`; the mistakes were copied faithfully | line 1 `distribution_first_term_only` (high) |
| | all-4 run, 13:53 | ❌ upstream **503** | the student got "temporarily unavailable" (metadata-only log: `status=503, size=198`) | — |
| | post-fix, 14:41 | ❌ 503, then ✅ 200 on retry | same three lines, confidence 1.0; `notes: ""` | line 1 `distribution_first_term_only` (high) |
| `synthetic-fractions-multistep.png` | all-4 run, 13:53 | ✅ 200 | `(2x + 1)/5 = 5/6` · `6(2x + 1) = 25` · `12x = 19` (0.95) | line 1 `fraction_addition` (high) |
| `synthetic-crossed-out-correction.png` | all-4 run, 13:53 | ✅ 200 | `4x - 2 = 12` **crossed_out: true** · `4x - 8 = 12` · `4x = 4` | line 3 `transposition_sign` (medium): the LV-1 fix, confirmed live |
| `synthetic-unreadable-line.png` | all-4 run, 13:53 and post-fix 14:41 (503, then 200) | ✅ 200 | `3x = 17 - 5 = 11` **crossed_out: true, confidence 0.8** · `x = 4` | `correct` (the smudged line was treated as crossed out) |

**Summary:** each of the 4 fixtures has at least one successful live transcription, though not all within the same run. Three transient upstream 503s were handled cleanly (friendly message, metadata-only log, success on retry).

## 2. Browser end-to-end run (real API call, no mocking) at 13:54 UTC
Real app, real browser, real Gemini request (`live_browser_e2e.json`), using `synthetic-distribution-error.png`:
- Upload attempt 1 returned **502** to the browser (Gemini returned 503). Attempt 2 returned **200**.
- The review screen showed `3x + 2 = 21` · `3x = 19` · `x = 19/3`.
- The session started in TUTORING with the **first error on line 1**. Hint level 2, then "I'm confused", went to **level 3** (strategy change).
- `answer_leaked_at_diagnosis: false` and `answer_leaked_after_confused: false`, both checked in the tutor conversation.
- The check `Expand: 3(y + 8)` was answered `3y + 24`, giving **DONE, verified = true**. The Teacher view unlocked with true answer `5`. There were no page errors; the only console error was the expected 502 from attempt 1.
- ⚠️ This run happened **before** the notes fix. Its review screen received the model note *"…wrote 3x + 2 instead of 3x + 6…"*, which reveals the correction (see 3a). The run's leak checks covered the tutor conversation only, not the review screen.

The earlier **mocked-provider** browser workflow (14/14) is a different test: the Gemini reply was simulated and everything else was real. It must not be read as a live run.

## 3. Defects found only by live calls, and their status

**a. The model's `notes` revealed the correction.**
- Before the fix, three of the notes contained corrections, e.g. *"should be 12"* and *"wrote 3x + 2 instead of 3x + 6"*.
- **Fixed in `d49439b`:** the prompt now limits notes to photo legibility, and `_sanitise_notes()` drops any note containing maths or correction words.
- **Live after the fix (CLI):** notes were `""` and *"First line of working is crossed out."*
- A live browser re-run after the fix has **not** been done yet. The UI path is covered by unit tests.

**b. A smudged line was marked as crossed out.**
- On `synthetic-unreadable-line.png`, Gemini marked the smudged line `crossed_out: true` (**confidence 0.8**), both before and after the prompt change. The engine then skipped it and called the work `correct`.
- **Safeguard in `d49439b`:** the review screen highlights every line the AI marked as crossed out, with *"The AI thinks this line is crossed out — untick if it isn't"*, so the student confirms it before diagnosis. A line can no longer be silently dropped from the review screen.
- The model behaviour itself did **not** change, so this safeguard depends on the student checking that line. The command-line script still diagnoses the line as crossed out.

## 4. What is still not proven
- **PDF requirement "reads the student's handwritten attempt" on a genuine phone-camera photo: BLOCKED.** It needs one real photographed handwritten page processed end to end (upload, live transcription, review, diagnosis of the correct first error).
- **Anthropic (`claude-sonnet-5-5`) live calls: BLOCKED** (no `ANTHROPIC_API_KEY`).
- **No accuracy rate is claimed.** Four synthetic images can't support one.
