"""Targeted 3-question practice sets for a diagnosed misconception."""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from .checks import Check, grade, make_check
from .hints import tr
from .session import label


def make_practice_set(
    error_type: str,
    lang: str,
    base_seed: int,
    count: int = 3,
    exclude: set[str] | None = None,
) -> list[tuple[str, int, Check]]:
    """Build ``count`` distinct check questions alternating 'near' and 'transfer'."""
    seen: set[str] = set(exclude or set())
    items: list[tuple[str, int, Check]] = []
    seed = abs(base_seed) + 101
    for i in range(count):
        difficulty = "near" if i % 2 == 0 else "transfer"
        chosen: tuple[str, int, Check] | None = None
        for _ in range(120):
            chk = make_check(error_type, difficulty, lang, seed)
            key = chk.problem or chk.prompt
            if key not in seen:
                seen.add(key)
                chosen = (difficulty, seed, chk)
                seed += 1
                break
            seed += 1
        if chosen is None:
            chk = make_check(error_type, difficulty, lang, seed)
            chosen = (difficulty, seed, chk)
            seed += 1
        items.append(chosen)
    return items


@dataclass
class PracticeSession:
    """In-memory state for a 3-question practice drill."""

    id: str
    error_type: str
    lang: str
    items: list[tuple[str, int, Check]]
    session_id: str = ""
    index: int = 0
    score: int = 0
    finished: bool = False
    results: list[dict[str, Any]] = field(default_factory=list)
    last_feedback: dict[str, Any] | None = None
    created: float = field(default_factory=time.time)
    recorded_score: bool = False
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    def current_check(self, lang: str | None = None) -> Check | None:
        if self.finished or self.index >= len(self.items):
            return None
        difficulty, seed, _ = self.items[self.index]
        return make_check(self.error_type, difficulty, lang or self.lang, seed)

    def _encouragement(self, L: str) -> str:
        total = len(self.items)
        if self.score == total:
            return tr(
                L,
                "Clean sweep — you spotted the trap every time!",
                "शानदार — आपने हर बार इस गलती से बचकर सही हल निकाला!",
            )
        if self.score >= 2:
            return tr(
                L,
                "Solid work — keep double-checking this step next time.",
                "अच्छा प्रयास — अगली बार भी इस चरण को ध्यान से जाँचते रहिए।",
            )
        return tr(
            L,
            "Good effort — try one more round or review the rule above.",
            "अच्छी कोशिश — एक दौर और अभ्यास कीजिए या ऊपर दिया नियम दोहराइए।",
        )

    def summary_text(self, lang: str | None = None) -> str:
        if not self.finished:
            return ""
        L = lang or self.lang
        total = len(self.items)
        head = tr(L, f"{self.score}/{total} correct", f"{self.score}/{total} सही")
        return f"{head} — {self._encouragement(L)}"

    def submit(self, text: str, option: int | None, lang: str | None = None) -> dict[str, Any]:
        if lang in ("en", "hi") and lang is not None:
            self.lang = lang
        L = self.lang
        cur = self.current_check(L)
        if cur is None:
            return self.public(L)

        verdict, detail = grade(cur, text, option)
        if verdict == "unreadable":
            self.last_feedback = {
                "verdict": "retry",
                "text": tr(
                    L,
                    "Write a mathematical answer (e.g. y = 4 or 3y + 6) and try again.",
                    "गणित में उत्तर लिखिए (जैसे y = 4 या 3y + 6) और फिर कोशिश कीजिए।",
                ),
            }
            return self.public(L)
        if verdict == "form":
            msg = (
                tr(
                    L,
                    "Right value — now expand it cleanly without brackets.",
                    "मान सही है — अब बिना कोष्ठक के विस्तार में लिखिए।",
                )
                if detail == "expanded"
                else tr(
                    L,
                    "Combine it into a single fraction or number.",
                    "इसे एक ही भिन्न या संख्या में लिखिए।",
                )
            )
            self.last_feedback = {"verdict": "retry", "text": msg}
            return self.public(L)

        q_num = self.index + 1
        if verdict == "correct":
            self.score += 1
            fb = tr(L, "✓ Correct!", "✓ बिल्कुल सही!")
        elif verdict == "trap":
            fb = tr(L, f"Same trap — {detail}", f"वही गलती — {detail}")
        else:
            fb = tr(
                L,
                "Not quite — watch out for this step on the next question.",
                "पूरी तरह नहीं — अगले प्रश्न में इस चरण का ध्यान रखिए।",
            )

        self.results.append({"index": q_num, "verdict": verdict})
        self.last_feedback = {"verdict": verdict, "text": fb}
        self.index += 1
        if self.index >= len(self.items):
            self.finished = True
        return self.public(L)

    def public(self, lang: str | None = None) -> dict[str, Any]:
        L = lang if lang in ("en", "hi") and lang is not None else self.lang
        cur = self.current_check(L)
        return {
            "id": self.id,
            "error_type": self.error_type,
            "error_label": label(self.error_type, L),
            "lang": L,
            "index": min(self.index + 1, len(self.items)),
            "total": len(self.items),
            "score": self.score,
            "finished": self.finished,
            "question": cur.public() if (not self.finished and cur is not None) else None,
            "results": list(self.results),
            "last_feedback": self.last_feedback,
            "summary_text": self.summary_text(L),
        }


_PRACTICE: dict[str, PracticeSession] = {}
_MAX_PRACTICE = 500
_TTL_SECONDS = 3 * 60 * 60
_LOCK = threading.Lock()


def create_practice_session(
    error_type: str,
    lang: str,
    base_seed: int,
    *,
    session_id: str = "",
    exclude: set[str] | None = None,
) -> PracticeSession:
    items = make_practice_set(error_type, lang if lang in ("en", "hi") else "en", base_seed, count=3, exclude=exclude)
    ps = PracticeSession(
        id=uuid.uuid4().hex,
        error_type=error_type,
        lang=lang if lang in ("en", "hi") else "en",
        items=items,
        session_id=session_id,
    )
    with _LOCK:
        now = time.time()
        for pid in [k for k, v in _PRACTICE.items() if now - v.created > _TTL_SECONDS]:
            _PRACTICE.pop(pid, None)
        if len(_PRACTICE) >= _MAX_PRACTICE:
            oldest = min(_PRACTICE.values(), key=lambda x: x.created)
            _PRACTICE.pop(oldest.id, None)
        _PRACTICE[ps.id] = ps
    return ps


def get_practice_session(practice_id: str) -> PracticeSession | None:
    with _LOCK:
        ps = _PRACTICE.get(practice_id)
        if ps is not None and time.time() - ps.created > _TTL_SECONDS:
            _PRACTICE.pop(practice_id, None)
            return None
        return ps
