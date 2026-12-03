# Live vision validation (Google Gemini)

**What this is:** a verified record of the **real external Google Gemini API calls** made against AXIOM on 3 December 2026, kept strictly separate from automated `pytest` tests (`httpx.MockTransport`) and simulated-provider browser tests.
**Source logs (local scratch, gitignored, verified 0 API-key hits):** `live_gemini_probe.log`, `live_gemini_all4.log`, `live_gemini_post_fix.log`, `live_gemini_final_all4.log`, `live_browser_e2e.json`, `live_final_browser.json`, `uvicorn_live_final.log`.
**Times** are UTC (IST = UTC + 5:30). **Provider / model:** `gemini` / `gemini-3.5-flash-lite` via `scripts/live_vision_check.py` and the live FastAPI + Chrome browser app.

> **Important boundary:** Section 1–2 below cover the 4 **synthetic** Pillow-rendered handwriting fixtures in `samples/*.png`. Section 4 covers **real web-sourced handwriting photographs (`A01`–`A08`, `WEB-PHOTO`)** tested privately (`scratch/qa-private/`) with **live Gemini** and **unmocked Chrome E2E**. Web-sourced community photographs are **never republished** in GitHub/ZIPs and are **strictly distinguished from owner-camera photographs (`OWNER-CAMERA`)**, which have now **passed live** (Section 7).

## 1. Post-fix single-pass CLI runs (`15:01 UTC`, with bounded `502/503/504` retry)

| Fixture | API Outcome | What Gemini returned (after AXIOM's validation) | Engine diagnosis |
|---|---|---|---|
| `samples/synthetic-distribution-error.png` (`3(x + 2) = 21`) | ✅ HTTP `200` | `3x + 2 = 21` · `3x = 19` · `x = 19/3` (`confidence: 1.0`, `notes: ""`) | line 1 `distribution_first_term_only` (`high`) |
| `samples/synthetic-fractions-multistep.png` (`(2x)/3 + 1/2 = 5/6`) | ✅ HTTP `200` | `(2x + 1)/5 = 5/6` · `6(2x + 1) = 25` · `12x = 19` (`confidence: 0.95`, `notes: ""`) | line 1 `fraction_addition` (`high`) |
| `samples/synthetic-crossed-out-correction.png` (`4(x - 2) = 12`) | ⚠️ Transient `503` → `0.40s` auto-retry → ✅ `200` | `4x - 2 = 12` (`crossed_out: true`, `0.95`) · `4x - 8 = 12` (`0.98`) · `4x = 4` (`0.98`, `notes: ""`) | line 3 `transposition_sign` (`medium`) — **LV-1** verified live |
| `samples/synthetic-unreadable-line.png` (`3x + 5 = 17`) | ✅ HTTP `200` | `3x = 177 = 11` (`crossed_out: true`, `0.85`) · `x = 4` (`0.99`, `notes: ""`) | `correct` (smudged line marked `crossed_out`; safeguarded in browser UI) |

**Result:** With bounded exponential backoff (`0.4s`, `0.8s` on `502/503/504`), **all 4 synthetic fixtures succeeded in a single CLI run** with zero key leakage and `notes: ""` on all four.

## 2. Post-fix unmocked live browser E2E (`15:01 UTC`, zero route mocking)

Executed headless Google Chrome against `uvicorn` with live `GEMINI_API_KEY` (`live_final_browser.json`, screenshots `live-final-01`–`live-final-06`):
- **Flow A (`samples/synthetic-distribution-error.png`):**
  - Header chip displayed **`Photo reading: Google Gemini`**.
  - Upload returned **HTTP `200`** cleanly (`0` page errors, `0` console errors).
  - `#ai-notes` was **empty and hidden** (`ai_notes_hidden_in_review: true`) — verifying Defect A (`_sanitise_notes` + prompt hardening) live in the browser.
  - Submitted working → circled Line 1 (`FIRST SLIP`) → Level 2 hint → *"I'm still confused"* escalated to **Level 3** → `answer_leaked_at_diagnosis: false`.
  - Typed direct repair `3x + 6 = 21` → `3x = 15` → `x = 5` → passed check `Expand: 6(y + 4)` (`6y + 24`) → **`DONE`, `verified = true`**, Teacher view unlocked (`true_answer = "5"`).
- **Flow B (`samples/synthetic-unreadable-line.png`):**
  - Gemini returned `"3x = 17 - 5 = 11"` (`crossed_out: true`, `confidence: 0.8`) and `"x = 4"` (`1.0`, `notes: ""`).
  - Review screen immediately highlighted Line 1 (`ai-crossed`) and displayed **`"The AI thinks this line is crossed out — untick if it isn't"`** (`live-final-05-review-ai-crossed-warning.png`).
  - Clicking the toggle cleanly unticked it, cleared the warning, and kept the line editable (`ai_crossed_count_after_untick: 0`, `live-final-06-review-unticked.png`).

## 3. Defects surfaced via live testing and resolved

1. **Pre-diagnosis `notes` leak (resolved in `d49439b`, verified live):** Pre-fix Gemini runs volunteered corrections like *"wrote 3x + 2 instead of 3x + 6"* inside `notes`. Tightened `PROMPT` + added `_sanitise_notes()` stripping maths/correction wording; post-fix CLI & live browser runs showed `notes: ""` (`#ai-notes` hidden).
2. **Smudged line marked `crossed_out: true` (safeguarded in `d49439b`, verified live):** Review UI highlights AI-marked crossed-out lines with an explicit untick prompt so smudged working is never silently suppressed without student confirmation.
3. **Transient upstream Gemini `503` responses (resolved in this release):** Added bounded backoff (`0.4s`, `0.8s`, max `2` retries) strictly for `502`/`503`/`504` (`_post_with_retry`), never retrying `429`/`401`/`403`/`404`/`500` so quota is protected.

## 4. Live Gemini validation on web-sourced real handwriting photographs (`WEB-PHOTO`, `15:21–15:30 UTC`)

All `8/8` referenced web sources (`A01`–`A08`) were fetched cleanly into a private gitignored directory (`12` controlled sequential live `gemini-3.5-flash-lite` requests: `9` in-scope linear algebra problems/crops, `3` out-of-scope / incomplete transcription-only checks; `12/12` HTTP `200`, `notes: ""` on all `12`). Third-party photographs are kept strictly private and never committed.

- **Key qualitative findings & fixes driven directly by real photos (`real-photo-validation` branch):**
  1. **Mixed-fraction parsing bug fixed (`parsing.py`, `transcriber.py`):** Handwritten answers `x = 2 6/11` (`A06_p3`, genuine dropped-minus-sign error on `11x = -28`) and `x = 1 1/15` (`A06_p2`, inverted `15/16`) were initially transcribed as `x = 2 (6)/(11)` / `x = 1/16`, and whitespace mixed numbers like `-2 6/11` parsed via implicit multiplication as `-2 * 6/11 = -12/11` instead of `-(2 + 6/11) = -28/11`. Fixed `_MIXED_FRACTION` normalisation and clarified mixed-number/label rules in `PROMPT`. Post-fix live CLI (`scripts/live_vision_check.py`) on `A06_crop_p2` read `x=1 1/15` verbatim; post-fix unmocked live Chrome E2E on `A06_crop_p3` read `x=2 6/11`, accurately diagnosed `sign_slip` on Line 4, escalated `"I'm confused"` to Level 3, accepted the student's mixed-number repair `x = -2 6/11`, completed `CHECK` → `DONE` (`verified = true`), and unlocked Teacher view (`-28/11`, `0` page/console errors).
  2. **Notebook item/solution prefix stripping (`parsing.py`):** Extended `_LEADING_NOISE` for unparenthesized letter labels (`c) 6x + 5 - x = 6x - 4` from `A03_c`) and notebook headers (`Sol.`, `Sol:-`, `Ans.` from `A02_b`/`A04_p6`) while preserving real negative signs (`Sol. -2x = 4`).
  3. **Real crossed-out scribble & Review safeguard (`A03_c`, `A08`):** On `A03_c`, pre-fix live Chrome E2E observed Gemini flag the scribbled-out line (`crossed_out: true`), triggering AXIOM's `.ai-crossed` warning banner and untick/retick safeguard; on `A08` (out-of-scope 2-variable system, transcription-only, PII cropped), large diagonal cross-out loops were returned with `crossed_out: false`, reinforcing why interactive Review confirmation remains essential.

## 5. Validation status summary (owner-camera & Anthropic)

- **Owner-captured camera-photographed notebook benchmark (`OWNER-CAMERA`, `Solve 3(x + 2) = 15`): now PASSED** (see §7).
- **Anthropic (`claude-sonnet-5-5`) live calls: NOT AUTHORIZED / BLOCKED.** The owner opted out of separate paid Anthropic API credits; Anthropic contract behavior is covered only by mocked `httpx.MockTransport` tests.

## 6. Independent re-check of the real-photo logs (3 Dec 2026, about 16:10 UTC)
I read the raw logs (`live_real_photos_gemini.log/.json`, `live_cli_a06_p2_postfixed.log`, `real_photo_browser_prefixed.json`, `real_photo_browser_postfixed.json`; all contain 0 API-key matches) and re-ran diagnosis on the logged transcriptions with the current engine.
- **Confirmed:** 12/12 live Gemini requests succeeded, and all `notes` were empty. A06_p3 ran end to end in the browser with no mocking (`sign_slip` on the dropped minus, then repaired to `DONE`, `verified: true`). In the earlier A03 browser run, the crossed-out notice appeared and untick/retick worked.
- **`ENGINE_ERROR` in the corpus log was a QA-script bug, not an app bug:** the script read a `status` field the `Diagnosis` object does not have (it is `final_status`). Re-run on the logged transcriptions:

| Photo | Engine result (current code) | Check by hand |
|---|---|---|
| A01_eq1, A02_b, A02_c, A03_c, A05_full | `correct` | ✅ every step and answer is right |
| A06_p2 | `wrong`, line 4 `arithmetic_slip` (high) | ✅ `16x = 15` gives `15/16`, not the written answer |
| A06_p3 | `wrong`, line 3 `sign_slip` (high) | ✅ `11x = -28` gives `-2 6/11`, not `2 6/11` |
| A04_p6 | `wrong`, line 1 `transposition_sign` (medium) | ⚠️ Gemini read the first line as `-10x-15-9x+21=5`, but `5(2x-3)` gives `10x`, and the student's next line `x+6=5` fits `10x`. This points to a **misread minus sign**, so correct work would be flagged unless the student fixes the line on the review screen |
| A04_p34 | `wrong`, line 4 | Not a fair test: the photo holds two different problems, and AXIOM handles one question per upload |

- **Not confirmed:** A06_p2's last line was read as `x=1/16` in one run and `x=1 1/15` in another, so which one matches the photo is unknown. The CLI itself logged "fidelity NOT confirmed". In the post-fix A03 browser run, Gemini marked no line as crossed out, so the notice did not appear there.
- **Takeaway:** on real handwriting, the review-and-edit screen matters. A single misread sign (A04_p6) changes the diagnosis.

## 7. Owner phone-camera photo (`OWNER-CAMERA`, 3 Dec 2026, 16:16 UTC)
The owner wrote `Solve: 3(x + 2) = 15` by hand with a deliberate mistake, photographed it on a phone, and it was run live with no mocking (`live_owner_camera_cli.log`, `live_owner_camera_browser.json`; 0 API-key matches). The photo is private and not committed.
- **Gemini read:** question `3(x+2) = 15`; lines `3x + 2 = 15` · `3x = 15 - 2` · `3x = 13` · `x = 13 / 3` (confidence 0.95, 0.95, 0.95, 0.85), `notes: ""`. I compared this with the photo by hand: all four lines match what is written, including the mistake, and the "Q)" and "Ans" margin labels were correctly left out. The script's own fidelity prompt could not run without a terminal, so it logs "not confirmed"; the hand check covers that.
- **Diagnosis:** `wrong`, first error **line 1** `distribution_first_term_only` (high); later lines follow from it. The first hint asks which terms the 3 multiplies, without giving the answer.
- **Browser, unmocked:** upload `200` in 2.1 s; 0 edits on the review screen; line 1 circled; hint level 2, then "I'm still confused" → level 3; repair `3x + 6 = 15` → `x = 3`; check `Expand: 4(y + 2)` answered `4y + 8` → `DONE`, `verified: true`. The Teacher view stayed locked until then. No page or console errors.
- **Recording run (4 Dec 2026, 19:01–19:03 UTC, 3 live calls):** used for `docs/media/live-handwriting.{mp4,gif}`. Attempts 1 and 2 returned `200` but read line 4 as `x = 13 ( 3` (the slanted slash read as a bracket), so they were stopped before diagnosis. Attempt 3 read all four lines correctly (line 4 at 0.9 confidence) and was recorded. Over the five live reads of this photo, line 4 was correct 3 times and lines 1–3 were correct every time. This is why the review-and-edit screen comes before any diagnosis.

