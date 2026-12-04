# Independent audit report (v1.1)

Audit date: 3 December 2026. Scope: every source file, test, configuration file and document in this repository, checked against the Seekho Stage 1 PDF.
Status labels: **VERIFIED** (executed here and observed), **COMPLETED** (implemented, but verification depends on something not available here), **NOT VERIFIED**, **BLOCKED**, **REQUIRES OWNER ACTION**.

## 1. Bugs found and fixed

| # | Severity | Finding | Fix | Regression test |
|---|---|---|---|---|
| 1 | **Critical** | **Remote code execution.** SymPy's `parse_expr` uses Python `eval()`. A working line such as `__import__('os').system(...)` ran on the server; the "is it algebra?" check only happened afterwards. | Character whitelist before parsing. Every run of letters except `sqrt`/`pi` is rewritten into single letters joined by `*`. The parser gets an empty `__builtins__` and only the SymPy constructors it needs. | `test_adversarial.py::test_code_injection_is_rejected_before_parsing` (10 payloads), `test_security.py::test_injection_over_http_is_rejected` |
| 2 | High | **Resource exhaustion.** `9^9^9^9` or `x^1000000` could hang the server. | Limits on line length, integer size, exponent size, power towers, expression size and polynomial degree (> 4 is unsupported); `sin`/`log` are rejected. | `test_expensive_inputs_are_rejected_quickly`, `test_high_degree_equation_is_unsupported_not_slow` |
| 3 | High | **Answer leak through the Teacher view.** The browser received the correct answer, each line's solution set and the fix evidence while the student was still working. | `public()` withholds these until the lesson ends (DONE or HANDOFF) and shows only evidence that describes the student's own mistake. | `test_teacher_view_hides_answers_until_finished` |
| 4 | High | **Answer leak at hint level 5** on one-step problems (`x/3 = 4`: the "corrected step" *was* `x = 12`). | If the corrected step is already a final answer, level 5 gives the move and a blank instead. | `test_hint_ladder_never_prints_final_answer` (4 problems) |
| 5 | High | **Outdated Gemini model.** Google now limits `gemini-2.5-flash` to accounts that used it before; a new key would fail. | Default changed to `gemini-3.5-flash-lite` (current stable, image input). Still configurable. | `test_default_models_are_current` |
| 6 | Medium | Gemini API key sent in the URL query string (can leak into logs or proxies). | Sent in the `x-goog-api-key` header instead. | `test_transcribe_gemini_with_mock_transport` asserts the key is not in the URL |
| 7 | Medium | Raw provider error text shown to students. | Mapped to plain messages (bad key, wrong model, rate limit, outage, timeout); details go to the server log only. | `test_provider_errors_are_student_friendly`, `test_timeout_is_reported` |
| 8 | Medium | Unreadable lines (`?`) were skipped and diagnosis carried on around them. | `POST /api/sessions` returns 422 listing the lines, and the review screen highlights them. Crossed-out lines are allowed. | `test_unreadable_lines_block_diagnosis`, `test_crossed_out_unreadable_line_is_allowed` |
| 9 | Medium | Crash (HTTP 500) on identities such as `0 = 0` (NaN comparison). | Guarded; each step is now wrapped so an unexpected SymPy edge case shows "not checked" instead of crashing. | `test_identity_does_not_crash` |
| 10 | Medium | `0 = 2` (correctly concluding "no solution") was reported as unfinished. | Statements with no variable count as conclusions. | `test_contradiction_is_a_valid_conclusion` |
| 11 | Medium | Extraneous roots from squaring, or roots of equations with no real solution, were "unclassified" (`EmptySet` is not a `FiniteSet`). | Root comparison now uses plain Python sets. | `test_extraneous_root_from_squaring`, `test_no_real_roots_gained_solution` |
| 12 | Medium | Two mistakes that cancel out were just "wrong". | New status `right_answer_wrong_working`, with its own tutor message. | `test_two_cancelling_errors_flagged…`, `test_right_answer_wrong_working_message` |
| 13 | Medium | `1/2x` silently parsed as `x/2`. | Rejected as ambiguous; the student is asked to add brackets. | `test_ambiguous_division_asks_for_brackets` |
| 14 | Medium | `x == 3` parsed as the expression `3`. | Rejected. | included in the injection tests |
| 15 | Medium | Decompression-bomb images; whole upload read into memory before the size check; GIF/BMP accepted. | Pixel cap (40 MP) checked before decoding, bounded read (HTTP 413), JPEG/PNG/WEBP only, EXIF stripped on re-encode. | `test_decompression_bomb_rejected_quickly`, `test_oversized_upload_413`, `test_metadata_is_stripped_on_reencode` |
| 16 | Low | Short 48-bit session IDs, no expiry, no locking. | 128-bit IDs, 3-hour expiry, store lock and per-session lock. | `test_session_ids_are_long_and_expire` |
| 17 | Low | No security headers, no rate limits, public `/docs`. | CSP (no inline scripts, no eval), nosniff, no-referrer, `no-store` on API responses, per-client rate limits, `/docs` disabled, generic 500 handler. | `test_security_headers`, `test_transcribe_rate_limited`, `test_api_docs_disabled` |

## 2. What genuinely works (VERIFIED here)
- **Tests:** `pytest`: **345 passed** (Python 3.13). `ruff check app tests scripts`: clean. `mypy app`: no issues in 17 files. `pip-audit -r requirements.txt`: no known vulnerabilities.
- **Clean install (re-run for v1.1):** fresh virtualenv → `pip install -r requirements-dev.txt` → `pytest` 345 passed, ruff clean, mypy clean.
- **Headless Chromium under the production CSP** (`/tmp` scripts, results recorded below):
  - Demo A: verified end to end.
  - Demo B: verified end to end, including trap recognition.
  - Typed input: an unreadable line is rejected and highlighted.
  - One-step problem: no answer leak across all hint levels; handoff and **Try again** appear.
  - Teacher view: hides the answer until the lesson ends.
  - Upload with no key: falls back to the review screen with an explanation.
  - Mobile (390 px) in Hindi: no horizontal overflow.
  - **Zero console errors or CSP violations.**
- **Demo footage:** real screen recordings of both demos running in the app (`demo-A-riya.mp4`, 29 s; `demo-B-arjun.mp4`, 40 s; no audio).

## 3. What is mocked or not verified
| Item | Status | Why / how to verify |
|---|---|---|
| Live Gemini transcription of a real handwritten photo | **BLOCKED** | No API key in the audit environment. Run `python scripts/live_vision_check.py photo.jpg` with a key in `.env`. |
| Live Anthropic transcription | **BLOCKED** | Same. Request shape checked against the documented Messages API: `x-api-key`, `anthropic-version: 2023-06-01`, base64 image blocks. Model `claude-sonnet-5-5`. |
| Request and response shapes for both providers | **VERIFIED against mocks only** | Contract tests check headers, payload and parsing; the real services may still behave differently. |
| How faithfully the vision model copies mistakes | **NOT VERIFIED** | Depends on the model. The student review screen is the safeguard. |
| Hindi wording quality | **NOT VERIFIED** | Not reviewed by a native-speaking teacher. |
| GitHub publication | **REQUIRES OWNER ACTION** | This session can push to an existing repo but cannot create one. |
| Deployment | **NOT DONE** | Needs the public repo first; not required by the brief. |
| Narrated demo video ≤ 5 min | **REQUIRES OWNER ACTION** | Silent footage of both demos is provided; your voice and a real photo upload are needed. |

> **Addendum, 4 Dec 2026 (historical table above left unchanged):** real Google Gemini requests (`gemini-3.5-flash-lite`) have since succeeded across all four synthetic fixtures, eight genuine web-sourced handwriting sources (`A01`–`A08` private QA corpus), and the owner's own phone-camera photo (`Solve 3(x + 2) = 15`, zero mocking end-to-end); note sanitising (`_sanitise_notes`), student confirmation for AI-marked `crossed_out` lines, bounded `502`/`503`/`504` retries, mixed-fraction parsing, and `Q1.`/`Solve:` prefix normalisation were also added. `main` now has **532 tests**. Live Anthropic calls remain **NOT AUTHORIZED / BLOCKED** (no paid Anthropic credits). Evidence: [LIVE_VALIDATION.md](LIVE_VALIDATION.md).

## 4. Remaining design limitations (honest)
- **Equivalent solution sets prove that each line is *true*, not that the student's *method* was sound.** For example, jumping straight from the question to `x = 8` is accepted. The understanding check is what tests the method. This is a deliberate trade-off that keeps every valid alternative method accepted.
- Expression equivalence ignores domain issues (`x/x` versus `1`).
- The misconception library is finite (18 types); anything else is labelled "unclassified" rather than guessed.
- Sessions and rate limits are in memory, for a single instance only.
- Supported: one-variable equations up to degree 4, plus expressions. Not supported: systems, inequalities, trigonometry, geometry, word problems.

## 5. Privacy summary
- Photos are processed in memory, re-encoded (which strips EXIF, including GPS), sent once to the configured provider, and never written to disk or logged.
- The upload card tells the student which provider receives the photo.
- Sessions keep only maths lines, have no names or accounts, and expire after 3 hours.
- No analytics, cookies or tracking.
- Note for Class 10 users: the third-party provider's own data policy applies to the photo. Use an API tier whose terms fit student data.
