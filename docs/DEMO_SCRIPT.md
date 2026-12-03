# Demo video plan (target 4:30, hard limit 5:00)

## Recorded demonstration asset
- `axiom-demo.mp4` (`2:24`, 1280×800 H.264 + AAC + `mov_text` captions) is attached to GitHub Release `v1.0.0` and linked from `README.md`. It captures live browser runs of AXIOM covering the intro, no-key upload fallback, typed unreadable-line guard (`x/3 = 4`), 5-hint no-leak handoff, Scenario A (Riya), Scenario B (Arjun + trap), Teacher view inspection, and Hindi mode.
- Representative sample images in `samples/` (`synthetic-distribution-error.png`, `synthetic-fractions-multistep.png`, `synthetic-crossed-out-correction.png`, `synthetic-unreadable-line.png`) are ready for live Vision API testing once a key is placed in `.env`.

## Setup (10 minutes)
- Recorder: OBS Studio (free) or the Windows Game Bar (`Win + Alt + R`) / macOS (`Cmd + Shift + 5`). 1920×1080, 30 fps, microphone on.
- Browser zoom 110–125%, hide bookmarks, close other tabs. Start the app: `uvicorn app.main:app`, open http://localhost:8000.
- Strongly recommended: put a Gemini key (https://aistudio.google.com/apikey) in `.env` and handwrite **one** attempt on paper (below). First run `python scripts/live_vision_check.py photo.jpg` to confirm the key and model work.
- Do a dry run of both demos once. Every demo reply is on the **Demo script** button, so no typing is needed.

## Handwritten sample to photograph (for segment 1)
Write on ruled paper, one line each:
```
Solve: 3(x + 2) = 21
3x + 2 = 21
3x = 19
x = 19/3
```
Expected: the tutor circles line 1 (*only the first term in the bracket was multiplied*) and asks which terms the 3 multiplies.

## Script

| Time | Screen | Say (roughly) |
|---|---|---|
| 0:00–0:25 | Home page | "Most AI tools ignore a student's attempt and print the answer. AXIOM — Understand the Why — does what a teacher does: it reads your notebook, circles the one line where your thinking slipped, and helps you fix it yourself." |
| 0:25–1:15 | **Segment 1, real photo.** Upload the photo → *Read my work* → review screen (point at the confidence %) → *Looks right* | "A vision model only *transcribes*, copying my mistakes exactly, and I can correct it. Then SymPy checks every step. It found line 1, and look: it asks which terms the 3 multiplies, it doesn't tell me." (If you have no key: use *Type it instead* and say photo reading needs a key.) |
| 1:15–2:15 | **Segment 2: Demo A, Riya.** Click the demo; tap the script button 5 times | "Riya moved −7 across without changing its sign. Line 1 is circled; lines 2–3 are marked as following from it. One question; she answers; she rewrites the line herself; it turns green. Because she needed only one hint, she gets a *transfer* question with variables on both sides, and she gets it. Understanding verified." |
| 2:15–3:50 | **Segment 3: Demo B, Arjun.** Tap through the script slowly | "Arjun divided by x and lost x = 0, a conceptual mistake, not a slip. He picks the wrong option (probe). He says he doesn't understand, so the tutor **changes strategy**: a different example, y² = 3y, and a smaller question. He factorises. Then he drops a root again; the tutor spots the new mistake and targets the zero-product rule. On the check he falls into the same trap (y = 2), and the tutor names it. Second try: verified. It never gave him the answer." |
| 3:50–4:20 | *Teacher view* on Arjun | "Under the hood: the step table, the error type with evidence, and the strategy log, which is the path from point to probe to new explanation to check." |
| 4:20–4:40 | Toggle हिं; open Demo B for a second | "Hints also work in Hindi." |
| 4:40–4:55 | Home | "The AI reads, the maths judges, the tutor teaches. Thank you." |

## Expected outputs (verified by automated tests)
- **Riya**: error = *transposition_sign* on line 1; strategy log `L1:point → fixed → check:transfer → verified`; check `7y + 8 = 3y + 32`, answer `y = 6`.
- **Arjun**: error = *divide_by_variable* on line 2; log `L1:point → L2:probe → L3:concept → fixed → L1:point → fixed → check:near → verified`; check `y² = 2y`; trap `y = 2` recognised; answer `y = 0 or y = 2`.

## Checklist
- [ ] Under 5:00 · [ ] audio clear · [ ] both demos shown · [ ] one real photo (or explain why not) · [ ] uploaded as **Unlisted** YouTube/Drive (anyone with link) · [ ] link pasted into README · [ ] committed **before 4 Dec 12:00 IST**
