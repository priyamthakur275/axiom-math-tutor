"""Tests for Phase 1: 3-question trap practice after session completion."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.math_engine.diagnosis import LineInput, diagnose
from app.tutor.practice import get_practice_session, make_practice_set

client = TestClient(app)


def _as_line(mode: str, answer: str) -> str:
    if mode == "solve":
        vals = [v.strip() for v in answer.strip("[]").split(",")]
        return "y = " + " or y = ".join(vals)
    return answer


@pytest.mark.parametrize(
    "etype",
    [
        "transposition_sign",
        "distribution_first_term_only",
        "divide_by_variable",
        "square_of_sum",
        "fraction_addition",
        "partial_division",
        "missing_plus_minus",
        "domain_violation",
    ],
)
def test_practice_set_has_three_distinct_verified_questions(etype: str) -> None:
    items = make_practice_set(etype, "en", base_seed=42)
    assert len(items) == 3
    assert [d for d, _, _ in items] == ["near", "transfer", "near"]
    prompts = [chk.prompt for _, _, chk in items]
    assert len(set(prompts)) == 3
    for _, _, chk in items:
        if chk.mode == "choice":
            continue
        task = "solve" if chk.mode == "solve" else "simplify"
        good = diagnose(chk.problem, task, [LineInput(_as_line(chk.mode, chk.expected))])
        assert good.final_status == "correct", (etype, chk.problem, chk.expected)
        if chk.trap:
            bad = diagnose(chk.problem, task, [LineInput(_as_line(chk.mode, chk.trap))])
            assert bad.final_status == "wrong", (etype, chk.problem, chk.trap)


def _finish_demo_a(lang: str = "en") -> str:
    r = client.post("/api/sessions", json={"source": "demo", "demo_id": "riya-quick", "lang": lang})
    assert r.status_code == 200
    sid = r.json()["id"]
    demos = client.get("/api/demos").json()
    script = next(d for d in demos if d["id"] == "riya-quick")["script"]
    for step in script:
        ev = {"type": step["type"], "lang": lang}
        if "text" in step:
            ev["text"] = step["text"]
        if "option" in step:
            ev["option"] = step["option"]
        res = client.post(f"/api/sessions/{sid}/events", json=ev)
        assert res.status_code == 200
    assert res.json()["phase"] == "DONE"
    return sid


def test_practice_api_hides_answers_detects_trap_and_scores() -> None:
    sid = _finish_demo_a("en")
    res = client.post("/api/practice", json={"session_id": sid, "lang": "en"})
    assert res.status_code == 200
    data = res.json()
    pid = data["id"]
    assert data["index"] == 1 and data["total"] == 3 and data["finished"] is False

    # Answer key must never appear in API responses before submission.
    ps = get_practice_session(pid)
    assert ps is not None
    raw = json.dumps(data)
    raw_get = json.dumps(client.get(f"/api/practice/{pid}").json())
    for forbidden_key in ("expected", "trap_note", "correct_option", '"trap"'):
        assert forbidden_key not in raw
        assert forbidden_key not in raw_get
    q1 = ps.current_check("en")
    assert q1 is not None and q1.trap is not None
    assert set(data["question"].keys()) == {"prompt", "kind", "options"}

    # Submit trap on question 1 -> trap_note shown
    r1 = client.post(
        f"/api/practice/{pid}/answer",
        json={"text": _as_line(q1.mode, q1.trap), "lang": "en"},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["last_feedback"]["verdict"] == "trap"
    assert q1.trap_note in d1["last_feedback"]["text"]
    assert d1["index"] == 2 and d1["score"] == 0

    # Submit correct answers on questions 2 and 3
    for _ in range(2):
        q = ps.current_check("en")
        assert q is not None
        rr = client.post(
            f"/api/practice/{pid}/answer",
            json={"text": _as_line(q.mode, q.expected), "lang": "en"},
        )
        assert rr.status_code == 200

    final = rr.json()
    assert final["finished"] is True
    assert final["score"] == 2
    assert "2/3 correct" in final["summary_text"]
    assert final["question"] is None


def test_practice_hindi_support() -> None:
    sid = _finish_demo_a("hi")
    res = client.post("/api/practice", json={"session_id": sid, "lang": "hi"})
    assert res.status_code == 200
    pid = res.json()["id"]
    ps = get_practice_session(pid)
    assert ps is not None
    for _ in range(3):
        q = ps.current_check("hi")
        assert q is not None
        rr = client.post(
            f"/api/practice/{pid}/answer",
            json={"text": _as_line(q.mode, q.expected), "lang": "hi"},
        )
        assert rr.status_code == 200
    assert "3/3 सही" in rr.json()["summary_text"]


def test_practice_requires_done_session_and_valid_error_type() -> None:
    r = client.post("/api/sessions", json={"source": "demo", "demo_id": "riya-quick", "lang": "en"})
    sid = r.json()["id"]
    assert client.post("/api/practice", json={"session_id": sid}).status_code == 409
    assert client.post("/api/practice", json={"error_type": "not_a_real_error"}).status_code == 400
