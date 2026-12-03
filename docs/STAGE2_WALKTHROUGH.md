# AXIOM — Stage 2 walkthrough notes

*(Product identity: **AXIOM — Understand the Why.**, previously known internally as Margin.)*

Read these before the interview. Each section has a simple version first, then the detail.

## 1. The one-line pitch
The AI *reads* (vision model transcribes), the *mathematics judges* (SymPy), the *tutor teaches* (a bounded hint state machine). An LLM never decides whether a step is right.

## 2. How do you know a step is wrong? (`equivalence.py`)
**Simple:** two lines of an equation are "the same equation" if they have the same answers. If line 2 has different answers from line 1, the step between them is wrong.
**Detail:** `solveset(..., Reals)` gives the exact solution set; we compare sets. That is the definition of equivalent equations, so any valid method passes, including unusual ones (tested). For expressions, `simplify(a - b) == 0`. We never sample numbers, because two expressions can agree at the sample points without being equal everywhere.

## 3. How do you know *what* the mistake was? (`misconceptions.py`, `classify_step`)
**Simple:** we know the common wrong rules. We apply each one to the previous line ourselves. If we land on exactly what the student wrote, that's their mistake.
**Detail:** parse with `evaluate=False` to keep `3(x+2)` as a product. Walk the tree; at each node apply wrong rules (first-term-only distribution, (a+b)²→a²+b², etc.). Each candidate is checked with the same equivalence test, so a label always has evidence. Then: flip one term's sign (did the term cross `=`? → transposition), gcd of both sides (divided by *x*?), one-sided operation, and replacing a number with *k* and solving (arithmetic slip). Several matches → confidence *medium*.

## 4. Careless vs conceptual
Sign and arithmetic slips start as *careless*; rule-based mistakes are *conceptual*. If a student makes the *same* careless slip twice, we re-label it *conceptual (repeated)* and jump to the concept explanation.

## 5. Adaptivity (`session.py`)
Levels 1 point → 2 probe → 3 concept → 4 scaffold → 5 show one step → handoff (5 "another hint" steps from level 1 reach handoff). A wrong probe answer or "another hint" goes +1. "Simpler" or "confused" jumps to 3. Repeating the same error jumps to 3. A new, different error restarts at 1. Quick learners (fixed by level ≤ 2 with no wrong attempts) get a *transfer* check; others get a *near* check with a rule reminder. A check answer equal to the misconception's "trap" gets targeted feedback. Two failed checks are reported honestly as *needs more practice*.

## 6. Likely questions
- **"What if the OCR is wrong?"** The student confirms or edits every line first; low-confidence lines are highlighted; a `?` forces low confidence; a low-confidence broken line makes the tutor say it might have misread.
- **"Why not let GPT/Gemini diagnose?"** LLMs make arithmetic and logic errors, and a tutor that accepts a wrong correction teaches the wrong thing. Deterministic checking can be tested; the suite has 459 tests.
- **"What about move-and-combine errors like `4x - 8 = 12 → 4x = 4`?"** `_transposition_combined` rebuilds moving a constant across `=` with the wrong sign and combining it into the target side, labelling it `transposition_sign` (medium confidence, `arithmetic_slip` preserved as alternative) rather than falsely praising the student's method as an arithmetic slip.
- **"What if a student submits the full repaired equation directly while a scalar probe is open?"** `_is_line_attempt_during_probe` routes genuine equation/expression rewrites to `_on_line` without penalizing `probes_wrong`, while wrong scalar guesses (like `x = 5`) still count against the probe and understanding still requires completing the `CHECK` step.
- **"Does the hint ever give the answer?"** No. Level 5 shows one corrected step only, and a test asserts the final answer never appears in hints.
- **"Extraneous roots / division by zero?"** `solveset` excludes values that make a denominator zero; the `domain_violation` check catches answers that do.
- **"What doesn't it handle?"** Two-variable systems, inequalities, trig, geometry, word problems. It says so instead of guessing.
- **"Why FastAPI + vanilla JS?"** Small, explainable, no build step, easy to deploy.
- **"Where did AI help?"** I used Claude as a coding assistant (allowed). The architecture and the decisions are documented here, and I can explain each file.

## 7. Security and robustness (likely follow-ups)
- **"SymPy's `parse_expr` uses `eval` — isn't that dangerous?"** Yes. An early version was exploitable, and the audit found it (docs/AUDIT_REPORT.md #1). Now: a character whitelist; every run of letters becomes single-letter variables joined by `*`; an empty `__builtins__`; only the SymPy constructors the parser needs. 10 injection payloads are tested.
- **"What stops `9^9^9^9` from hanging the server?"** The unevaluated tree is checked *before* any evaluation: size, integer and exponent limits, no power towers, polynomial degree ≤ 4 when solving.
- **"Can a student cheat through the Teacher view or devtools?"** No. The answer key, the solution sets and the fix evidence are withheld server-side until the lesson ends.
- **"What happens to the photo?"** It is processed in memory, re-encoded (EXIF/GPS removed), sent once (with bounded retry only on transient `502`/`503`/`504` gateway errors) via `run_in_threadpool`, never stored or logged. Provider responses require strict JSON `bool` values, `_sanitise_notes()` strips any accidental maths or correction remarks from model notes, AI-flagged `crossed_out` lines require confirmation in Review, and non-200 or malformed errors log only metadata (`provider`, `status`, sanitized MIME type, byte size). Sessions expire after 3 hours.
- **"Why `gemini-3.5-flash-lite`?"** Google limits `gemini-2.5-flash` to existing users; 3.5 Flash-Lite is the current stable low-cost model with image input. The model is configurable.
- **"Does matching solution sets prove the method was right?"** No, only that each line is true. That's a deliberate trade-off so that every valid method is accepted. The understanding check tests the method.

## 8. File tour (5 minutes)
`main.py` (routes) → `vision/transcriber.py` (prompt + JSON validation) → `math_engine/parsing.py` → `equivalence.py` → `misconceptions.py` → `diagnosis.py` → `tutor/hints.py` → `tutor/session.py` → `tutor/checks.py` → `static/app.js` → `tests/`.
