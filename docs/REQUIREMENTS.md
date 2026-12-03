# Assignment compliance matrix

Source of truth: *Seekho AI Intern: Stage 1 Assignment* (released Thursday 3 Dec 2026, 2:00 PM IST; deadline **Friday 4 Dec 2026, 12:00 PM IST**; submitted through the placement office; Seekho reviews the last commit pushed before the deadline).
Status: **VERIFIED** = executed and observed · **COMPLETED** = implemented, live check blocked · **OWNER** = needs your action.

| # | Requirement | Source | Evidence | Status |
|---|---|---|---|---|
| 1 | Student uploads a photo of the question and their attempt | PDF "Context" | `POST /api/transcribe` (1–2 photos, JPEG/PNG/WEBP), upload card | VERIFIED (upload, validation, no-key fallback in browser); live reading COMPLETED |
| 2 | Transcribes without silently correcting mistakes | PDF "reads the handwritten attempt" | Transcribe-only prompt; `?` forces low confidence; no line is ever generated | COMPLETED (needs one live test with your key) |
| 3 | Student can review and edit the transcription | Engineering decision supporting #2 | Review screen; unreadable lines block diagnosis (422) | VERIFIED |
| 4 | Finds the earliest invalid step | PDF "finds the step where it went wrong" | `diagnosis.py`: first non-equivalent line | VERIFIED (`test_diagnosis.py`, `test_adversarial.py`) |
| 5 | Diagnosis is justified | PDF (implied) | Each label is rebuilt from the previous line; evidence and confidence shown in the Teacher view | VERIFIED |
| 6 | Does not reveal the answer | PDF "instead of giving away the answer" | Hint ladder; level 5 never prints a final answer; answer key withheld from the browser | VERIFIED (`test_hint_ladder_never_prints_final_answer`, `test_teacher_view_hides_answers_until_finished`) |
| 7 | Targeted hints | PDF "guides the student to fix it" | Hints built from the student's actual term, bracket or number | VERIFIED |
| 8 | Adapts when the student stays confused | PDF demo (2) | Confusion or "simpler" → concept level; repeated mistake → misconception repair; handoff | VERIFIED (Scenario B test and recording) |
| 9 | Less scaffolding for a quick student | PDF demo (1) | Fixed at level 1 → transfer check, profile "quick" | VERIFIED (Scenario A test and recording) |
| 10 | Understanding check | Engineering decision supporting "reach the correct solution" | `checks.py`, with trap recognition; every answer key re-verified by the engine | VERIFIED |
| 11 | Two student demos | PDF | Demos A and B in the app; `scenarios.py` | VERIFIED |
| 12 | Simple working web prototype | PDF | FastAPI + static frontend | VERIFIED |
| 13 | Public GitHub repo with working code | PDF | Repository prepared | **OWNER**: create the empty repo (I can then push), or push it yourself |
| 14 | No API keys committed | PDF | `.env` in `.gitignore`; secret scan clean | VERIFIED |
| 15 | README with setup and a short note on approach | PDF | `README.md` | VERIFIED |
| 16 | Demo video ≤ 5 min linked in README | PDF | Script `docs/DEMO_SCRIPT.md`; silent recordings of both demos provided | **OWNER**: record with narration, upload, replace the PENDING link |
| 17 | Individual work; open-source credited | PDF | README "Attribution and AI use" | VERIFIED; final ownership check is yours |
| — | Be able to explain every decision (Stage 2) | PDF | `docs/STAGE2_WALKTHROUGH.md` | OWNER: read it |
| — | Last commit before 4 Dec 12:00 IST | PDF | — | OWNER |

Not official requirements (my own decisions): Hindi, Teacher view, understanding checks with traps, security hardening, rate limits.
