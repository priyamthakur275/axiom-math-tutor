# Live vision validation (Google Gemini)

**What this is:** a verified record of the **real external Google Gemini API calls** made against AXIOM on 3 December 2026, kept strictly separate from automated `pytest` tests (`httpx.MockTransport`) and simulated-provider browser tests.
**Source logs (local scratch, gitignored, verified 0 API-key hits):** `live_gemini_probe.log`, `live_gemini_all4.log`, `live_gemini_post_fix.log`, `live_gemini_final_all4.log`, `live_browser_e2e.json`, `live_final_browser.json`, `uvicorn_live_final.log`.
**Times** are UTC (IST = UTC + 5:30). **Provider / model:** `gemini` / `gemini-3.5-flash-lite` via `scripts/live_vision_check.py` and the live FastAPI + Chrome browser app.

> **Important boundary:** All four images tested live are **synthetic** Pillow-rendered handwriting fixtures in `samples/*.png`. **No genuine camera-photographed handwritten notebook page has been processed yet.** See Section 4.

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

## 4. Remaining untested / blocked items

- **Genuine camera-photographed handwritten notebook benchmark (`Solve 3(x + 2) = 15`): BLOCKED.** No real phone-camera photograph is available in the workspace; four synthetic fixtures cannot establish real-world handwriting OCR accuracy.
- **Anthropic (`claude-sonnet-5-5`) live calls: NOT AUTHORIZED / BLOCKED.** The owner opted out of separate paid Anthropic API credits; Anthropic contract behavior is covered only by mocked `httpx.MockTransport` tests.
