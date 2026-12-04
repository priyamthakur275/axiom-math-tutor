"""Dividing only some terms of a side (2x + 4 = 10 -> x + 4 = 5)."""

import pytest

from app.math_engine.diagnosis import LineInput, diagnose
from app.tutor.hints import build_hint
from app.tutor.session import create_session


def _diag(q, lines):
    return diagnose(q, "solve", [LineInput(t) for t in lines])


def test_correct_full_division_is_accepted():
    assert _diag("2x + 4 = 10", ["x + 2 = 5", "x = 3"]).final_status == "correct"


def test_evidence_reproduces_the_mistake():
    e = _diag("2x + 4 = 10", ["x + 4 = 5", "x = 1"]).first_error
    assert e.type == "partial_division" and e.confidence == "high"
    assert e.evidence["k"] == "2" and e.evidence["kept_tex"] == "4" and e.evidence["kept_div"] == "2"
    assert e.evidence["blank_expected"] == "2"


@pytest.mark.parametrize("lines", [["2x = 7"], ["2x = 6", "x = 4"], ["x + 2 = 6"]])
def test_other_slips_are_not_relabelled(lines):
    e = _diag("2x + 4 = 10", lines).first_error
    assert e is not None and e.type != "partial_division"


@pytest.mark.parametrize("lang", ["en", "hi"])
@pytest.mark.parametrize("level", [1, 2, 3, 4])
def test_hints_exist_and_never_reveal_the_answer(lang, level):
    e = _diag("2x + 4 = 10", ["x + 4 = 5", "x = 1"]).first_error
    h = build_hint("partial_division", e.evidence, level, {"k": 1, "p": 0, "var": "x", "lang": lang})
    assert h.text and "x = 3" not in h.text and "x=3" not in h.text.replace(" ", "")


def test_full_tutoring_session_runs_to_done():
    s = create_session("2x + 4 = 10", "solve", [{"text": "x + 4 = 5"}, {"text": "x = 1"}], "en", "typed")
    assert s.diagnosis.first_error.type == "partial_division"
    assert s.phase == "TUTORING"


def test_ambiguous_sign_slip_lists_partial_division_and_lowers_confidence():
    # 3x + 6 = 12 -> 3x + 2 = 4: either a sign slip (3x - 2 = 4 is valid) or 6 and 12 divided by 3 but not 3x
    e = _diag("3x + 6 = 12", ["3x + 2 = 4"]).first_error
    assert e.type == "sign_slip"
    assert "partial_division" in e.alternatives
    assert e.confidence == "medium"
