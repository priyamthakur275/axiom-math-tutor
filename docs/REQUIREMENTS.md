# Assignment compliance matrix

Source of truth: *Seekho AI Intern: Stage 1 Assignment* (released Thursday 3 Dec 2026, 2:00 PM IST; deadline **Friday 4 Dec 2026, 12:00 PM IST**; submitted through the placement office; Seekho reviews the last commit pushed before the deadline).
Status: **PASS / VERIFIED** = executed and observed across `438` automated tests, Playwright E2E, Axe (`0` violations) & Lighthouse (`100/100`) · **BLOCKED** = implemented & tested via mocked HTTP transport, awaiting owner API key / real camera photograph · **OWNER** = requires owner action or interview readiness.

| # | Requirement | Source | Evidence | Status |
|---|---|---|---|---|
| 1 | Student uploads a photo of the question and their attempt | PDF "Context" | `POST /api/transcribe` (1–2 photos, JPEG/PNG/WEBP, EXIF/GPS stripped, `run_in_threadpool`), upload card | **PASS / VERIFIED** (upload, validation, EXIF stripping, `503` fallback in browser); live OCR **BLOCKED** (no key / phone photo) |
| 2 | Transcribes without silently correcting mistakes | PDF "reads the handwritten attempt" | Transcribe-only prompt; strict JSON booleans (`readable`/`crossed_out`); `?` forces `<= 0.4` confidence; `httpx.MockTransport` contract tests | **PASS / VERIFIED** (contract + strict validation); live OCR **BLOCKED** (no `GEMINI_API_KEY` / `ANTHROPIC_API_KEY` or real photo) |
| 3 | Student can review and edit the transcription | Engineering decision supporting #2 | Review screen; editable lines + cross-out toggle; unreadable lines block diagnosis (`422`) | **PASS / VERIFIED** |
| 4 | Finds the earliest invalid step | PDF "finds the step where it went wrong" | `diagnosis.py`: first non-equivalent line, including LV-1 move-and-combine sign detection (`_transposition_combined`) | **PASS / VERIFIED** (`test_diagnosis.py`, `test_adversarial.py`, `test_live_validation_regressions.py`) |
| 5 | Diagnosis is justified | PDF (implied) | Each label is rebuilt from the previous line; evidence, alternatives and confidence shown in Teacher view (keyboard-focusable step table) | **PASS / VERIFIED** |
| 6 | Does not reveal the answer | PDF "instead of giving away the answer" | Hint ladder; level 5 never prints a final answer; answer key withheld server-side until `DONE`/`HANDOFF` | **PASS / VERIFIED** (`test_hint_ladder_never_prints_final_answer`, `test_teacher_view_hides_answers_until_finished`) |
| 7 | Targeted hints | PDF "guides the student to fix it" | Hints built from the student's actual term, bracket or number; direct repaired equations accepted during open scalar probes | **PASS / VERIFIED** (`test_session.py`) |
| 8 | Adapts when the student stays confused | PDF demo (2) | Confusion or "simpler" → concept level; repeated mistake → misconception repair; bounded handoff | **PASS / VERIFIED** (Scenario B test and video) |
| 9 | Less scaffolding for a quick student | PDF demo (1) | Fixed at level 1 → transfer check, profile "quick" | **PASS / VERIFIED** (Scenario A test and video) |
| 10 | Understanding check | Engineering decision supporting "reach the correct solution" | `checks.py`, with trap recognition; every answer key re-verified by the engine | **PASS / VERIFIED** (`test_checks.py`) |
| 11 | Two student demos | PDF | Demos A (`riya-quick`) and B (`arjun-confused`), plus Extra (`meera-identity`) in `scenarios.py` | **PASS / VERIFIED** |
| 12 | Simple working web prototype | PDF | FastAPI + static frontend (`0` Axe violations, `100/100` Lighthouse Accessibility, `0` CSP errors) | **PASS / VERIFIED** |
| 13 | Public GitHub repo with working code | PDF | Published at `https://github.com/priyamthakur275/axiom-math-tutor` (`main` branch, `v1.0.0` release) | **PASS / VERIFIED** |
| 14 | No API keys committed | PDF | `.env` in `.gitignore`; metadata-only vision error logs; secret scan clean | **PASS / VERIFIED** |
| 15 | README with setup and a short note on approach | PDF | `README.md` (`438` tests, live vision check instructions, limitations) | **PASS / VERIFIED** |
| 16 | Demo video ≤ 5 min linked in README | PDF | Narrated & captioned `axiom-demo.mp4` (`2:24`, `1280×800`, H.264/AAC/`mov_text`) hosted on `v1.0.0` release and linked in `README.md` | **PASS / VERIFIED** |
| 17 | Individual work; open-source credited | PDF | `README.md` "Attribution and AI use" | **PASS / VERIFIED**; final ownership attestation is **OWNER** |
| — | Be able to explain every decision (Stage 2) | PDF | `docs/STAGE2_WALKTHROUGH.md` | **OWNER**: review before interview |
| — | Last commit before 4 Dec 12:00 IST | PDF | Push/submit before deadline via placement office | **OWNER** |

Not official requirements (engineering decisions): Hindi UI & tutoring, Teacher view, understanding checks with traps, security hardening (whitelisted SymPy AST, CSP, EXIF/GPS stripping, strict JSON booleans, metadata-only error logs), threadpool transcription, per-client rate limits, WCAG/Axe accessibility polish.
