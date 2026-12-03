"""Seeded demo scenarios.

These are *pre-transcribed* student attempts, so the two required
demonstrations work without an API key and give the same diagnosis every time.
They are labelled as demos in the UI. The diagnosis, hints, and checking of
the student's replies all run through the real engine; only the transcription
step is skipped.

``script`` lists the student replies used in the demo video. The UI offers
them as clickable suggestions, but you can type anything else.
"""

from __future__ import annotations

from typing import Any

SCENARIOS: list[dict[str, Any]] = [
    {
        "id": "riya-quick",
        "student": "Riya",
        "title": "Gets it quickly",
        "summary": "Linear equation · moves −7 across '=' without changing its sign",
        "question_text": "Solve for x: 5x − 7 = 3x + 9",
        "question": "5x - 7 = 3x + 9",
        "task": "solve",
        "lines": [
            {"text": "5x - 3x = 9 - 7", "confidence": 0.95},
            {"text": "2x = 2", "confidence": 0.97},
            {"text": "x = 1", "confidence": 0.98},
        ],
        "script": [
            {"type": "probe_answer", "option": 1, "label": "Its sign changes (+ ↔ −)"},
            {"type": "line", "text": "5x - 3x = 9 + 7"},
            {"type": "line", "text": "2x = 16"},
            {"type": "line", "text": "x = 8"},
            {"type": "check_answer", "text": "y = 6"},
        ],
    },
    {
        "id": "arjun-confused",
        "student": "Arjun",
        "title": "Stays confused",
        "summary": "Quadratic · divides both sides by x and loses the solution x = 0",
        "question_text": "Solve for x: x² = 5x",
        "question": "x^2 = 5x",
        "task": "solve",
        "lines": [
            {"text": "x^2 = 5x", "confidence": 0.93},
            {"text": "x = 5", "confidence": 0.97},
        ],
        "script": [
            {"type": "probe_answer", "option": 0, "label": "Yes, always safe"},
            {"type": "probe_answer", "text": "I don't understand"},
            {"type": "probe_answer", "text": "x"},
            {"type": "line", "text": "x(x - 5) = 0"},
            {"type": "line", "text": "x = 5"},
            {"type": "probe_answer", "option": 1, "label": "Either one — so check each bracket"},
            {"type": "line", "text": "x = 0 or x = 5"},
            {"type": "check_answer", "text": "y = 2"},
            {"type": "check_answer", "text": "y = 0 or y = 2"},
        ],
    },
    {
        "id": "meera-expand",
        "student": "Meera",
        "title": "Extra: algebra identity",
        "summary": "Simplify (x + 3)² − 2x · writes (x + 3)² = x² + 9",
        "question_text": "Simplify: (x + 3)² − 2x",
        "question": "(x + 3)^2 - 2x",
        "task": "simplify",
        "lines": [
            {"text": "= x^2 + 9 - 2x", "confidence": 0.9},
            {"text": "= x^2 - 2x + 9", "confidence": 0.95},
        ],
        "script": [],
    },
]


def get_scenario(scenario_id: str) -> dict[str, Any] | None:
    return next((s for s in SCENARIOS if s["id"] == scenario_id), None)
