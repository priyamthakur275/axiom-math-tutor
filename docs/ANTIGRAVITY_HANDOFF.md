# Antigravity handoff: UI/UX refinement pass

> **Product identity note:** **AXIOM — Understand the Why.** was previously known internally as Margin during earlier engineering and audit phases.

Paste the **Prompt** section into Google Antigravity. The rest is reference.

## Prompt

> You are refining the visual design of **AXIOM** (formerly Margin), a Class 10 maths tutor. The educational logic is finished and tested. Your job is **visual and interaction polish only**.
>
> **You may edit:** `static/styles.css`, `static/index.html`, and the *rendering* functions in `static/app.js` (`renderDemos`, `renderNotebook`, `renderChat`, `visualHtml`, `summaryHtml`, `renderComposer`, `renderTeacher`, `openReview`, `addEditLine`) plus the `T` string tables (keep every key in both `en` and `hi`).
>
> **Do not edit:** anything in `app/` (Python), `tests/`, `static/mathtext.js`, `static/vendor/`. Do not change `api()`, `send()`, the request bodies, or the event `type` values. Do not add frameworks, build steps, CDNs, inline `<script>` blocks, `eval`, or third-party fonts loaded from the network: the Content-Security-Policy is `script-src 'self'` and fonts are vendored.
>
> **Design goals:** a calm "teacher's red pen on a notebook" look; maths is the hero (KaTeX, generous size); the first wrong line is unmistakable; tutor and student turns are clearly distinct; the hint level (1–5) reads as progress, not punishment; the mobile layout (≥ 360 px) is the primary target; WCAG AA contrast; visible keyboard focus; `prefers-reduced-motion` respected. Avoid gradients, glassmorphism, chatbot avatars, emoji clutter and dashboard cards.
>
> **Known weaknesses to fix:**
> 1. On desktop the notebook column has a lot of empty space below short attempts. Consider letting the chat take more width, or a compact notebook.
> 2. On mobile the chat sits below the notebook, so the student scrolls past their work to reach the hint. Consider a sticky mini-notebook showing just the circled line, or tabs.
> 3. The composer (choices + input + helper pills + demo script) is visually busy; establish a hierarchy.
> 4. Teacher view is a plain table; make it scannable, and keep the "shown when the lesson ends" behaviour.
> 5. The review screen's confidence chips and "crossed out" toggle need clearer affordances.
> 6. Loading states: add a skeleton for the first tutor message; keep the existing `.typing-wrap` element (tests wait for it to disappear).
>
> **Acceptance criteria:** every check in "Regression checklist" below passes; no console errors or CSP violations; Lighthouse accessibility ≥ 95 on the home and tutor views; layout works at 360, 390, 768, 1366 and 1920 px.

## Stable contracts (must not change)

| Contract | Detail |
|---|---|
| `GET /api/health` | `{ok, vision: {configured, provider, model}}` |
| `GET /api/demos` | list of `{id, student, title, summary, question_text, question, task, lines, script}` |
| `POST /api/transcribe` | multipart `files` (1–2) → `{readable, task, question_text, question_math, lines:[{text, confidence, crossed_out}], notes, source}`; errors 400/413/422/429/502/503 with `detail` |
| `POST /api/sessions` | `{question, task, lines, lang, source, demo_id}` → session; 422 `detail: {message, lines:[{line, reason}]}` for unreadable lines |
| `POST /api/sessions/{id}/events` | `{type: probe_answer\|line\|check_answer\|hint\|simpler\|confused\|explain\|retry, text?, option?, lang?}` |
| Session fields used by the UI | `phase, level, awaiting (probe\|line\|check\|none), probe{kind, options}, check{prompt, kind, options}, turns[{role, kind, text, level, strategy, visual, summary}], lines, fixed, continued, wrong_line, source, teacher{…, answers_hidden}` |
| Element IDs used by tests and recordings | `.demo`, `#script-next`, `#chat`, `.msg.tutor`, `.typing-wrap`, `#answer-input`, `#answer-form`, `#helpers [data-event]`, `#teacher-toggle`, `#teacher`, `#type-btn`, `#q-input`, `.edit-line input`, `#diagnose-btn`, `#review-error`, `#file-input`, `#read-btn`, `#ai-notes`, `.lang button[data-lang]` |

## Regression checklist (run after the redesign)
1. `pytest -q` → all pass (backend untouched).
2. Start `uvicorn app.main:app`. Demo A: tap the demo-script button until done → "Understanding verified".
3. Demo B: same → the trap message on the check, then "Understanding verified".
4. "Type it instead" → question `x/3 = 4`, line `x = 4 ?` → error that highlights line 1; fix to `x = 4` → circled line plus a hint; press "Another hint" ×5 (levels 2 → 3 → 4 → 5 → handoff) → handoff with **Try again**; the answer `x = 12` never appears.
5. Teacher view shows "shown when the lesson ends" before completion.
6. Switch to हिं → all UI and new tutor messages are in Hindi.
7. Upload a photo with no API key → the review screen explains photo reading is off.
8. Keyboard only: Tab reaches every control; Enter submits; focus is visible.
9. 390 px wide: no horizontal scroll.
