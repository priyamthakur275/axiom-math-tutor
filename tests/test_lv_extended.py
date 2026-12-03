"""Extended regression coverage for LV-1 (move-and-combine sign error) and LV-2 (live script
without a terminal), as required by the final release brief."""

import io
import sys
from pathlib import Path

import pytest

from app.math_engine.diagnosis import LineInput, diagnose
from app.tutor.session import create_session

ROOT = Path(__file__).resolve().parent.parent


def first(q, lines):
    d = diagnose(q, "solve", [LineInput(t) for t in lines])
    return d, d.first_error


# ---- LV-1: what must and must not be labelled as the sign misconception -------------------

@pytest.mark.parametrize("q,lines", [
    ("4x - 8 = 12", ["4x = 12 + 8", "4x = 20", "x = 5"]),   # correct transposition, shown
    ("4x - 8 = 12", ["4x = 20", "x = 5"]),                 # correct transposition, combined
    ("4x - 8 = 12", ["x - 2 = 3", "x = 5"]),               # valid alternative: divide first
    ("3x + 2 = x + 10", ["2x = 8", "x = 4"]),              # moves on both sides at once
])
def test_valid_methods_are_not_flagged(q, lines):
    d, fe = first(q, lines)
    assert fe is None and d.final_status == "correct"


@pytest.mark.parametrize("q,lines,line", [
    ("5x - 7 = 3x + 9", ["5x - 3x = 9 + 7", "2x = 17"], 2),
    ("2x + 5 = 11", ["2x = 7"], 1),
    ("4x - 8 = 12", ["4x = 21"], 1),
])
def test_genuine_arithmetic_slips_are_not_relabelled(q, lines, line):
    _, fe = first(q, lines)
    assert (fe.line, fe.type, fe.confidence) == (line, "arithmetic_slip", "high")


def test_visible_kept_sign_stays_high_confidence():
    _, fe = first("4x - 8 = 12", ["4x = 12 - 8"])
    assert (fe.type, fe.confidence) == ("transposition_sign", "high")


def test_sign_slip_without_a_move_is_its_own_type():
    _, fe = first("5x - 7 = 3x + 9", ["5x + 7 = 3x + 9"])
    assert fe.type == "sign_slip"


def test_combined_move_then_carried_forward():
    d, fe = first("2x + 5 = 11", ["2x = 16", "x = 8"])
    assert fe.type == "transposition_sign" and d.other_errors == []
    assert d.steps[2].status == "carried_forward"


def test_combined_move_then_independent_second_error():
    d, fe = first("2x + 5 = 11", ["2x = 16", "x = 9"])
    assert fe.line == 1 and d.other_errors == [2]


@pytest.mark.parametrize("q,lines", [("x^2 = 5x", ["x = 5"]),
                                     ("3(x + 2) = 15", ["3(x + 2) = 15", "3x + 2 = 15", "3x = 13"])])
def test_other_misconceptions_unchanged(q, lines):
    _, fe = first(q, lines)
    assert fe.type in ("divide_by_variable", "distribution_first_term_only")


# ---- LV-1: what the student actually sees -------------------------------------------------

def _hints(s):
    return [t for t in s.turns if t["kind"] == "hint"]


def test_hint_ladder_for_combined_move():
    s = create_session("4x - 8 = 12", "solve", [{"text": "4x - 8 = 12"}, {"text": "4x = 4"}], "en", "typed")
    l1 = _hints(s)[-1]["text"]
    assert "combined" in l1 and "$-8$" in l1 and "method" not in l1.lower()
    s.handle({"type": "hint"})                      # L2: what should -8 become?
    assert s.pending.kind == "math"
    s.handle({"type": "probe_answer", "text": "+8"})
    assert s.stats.probes_right == 1
    s.handle({"type": "line", "text": "4x = 12 + 8"})
    assert s.fixed == {2: "4x = 12 + 8"}


def test_combined_move_never_leaks_answer_across_all_levels():
    s = create_session("4x - 8 = 12", "solve", [{"text": "4x = 4"}], "en", "typed")
    for _ in range(6):
        s.handle({"type": "hint"})
    text = " ".join(t["text"] for t in s.turns if t["role"] == "tutor").replace(" ", "")
    assert "x=5" not in text and s.phase == "HANDOFF"


def test_visible_case_keeps_original_wording():
    s = create_session("4x - 8 = 12", "solve", [{"text": "4x = 12 - 8"}], "en", "typed")
    assert "now it is on the" in _hints(s)[-1]["text"]


def test_combined_move_hint_in_hindi():
    s = create_session("4x - 8 = 12", "solve", [{"text": "4x = 4"}], "hi", "typed")
    assert "जोड़ दिया" in _hints(s)[-1]["text"]


# ---- LV-2: scripts/live_vision_check.py -----------------------------------------------------

@pytest.fixture()
def live(monkeypatch):
    sys.path.insert(0, str(ROOT))
    import scripts.live_vision_check as mod
    from app.vision.transcriber import Transcription
    ok = Transcription(True, "solve", "Solve", "3(x + 2) = 21",
                       [{"text": "3x + 2 = 21", "confidence": 0.9, "crossed_out": False}], "", "mock")
    monkeypatch.setattr(mod, "transcribe", lambda images, settings: ok)
    return mod


SAMPLE = str(ROOT / "samples" / "synthetic-distribution-error.png")


def test_interactive_confirmation(live, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda prompt="": "y")
    assert live.main([SAMPLE]) == 0
    assert "CONFIRMED by you" in capsys.readouterr().out


def test_closed_stdin_preserves_result(live, monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    assert live.main([SAMPLE]) == 0
    out = capsys.readouterr().out
    # the transcription is printed BEFORE the optional prompt, and diagnosis still runs after it
    assert out.index('"3x + 2 = 21"') < out.index("Does this match")
    assert "NOT confirmed" in out and "distribution_first_term_only" in out


def test_provider_failure_exits_1_without_prompt(live, monkeypatch, capsys):
    from app.vision.transcriber import VisionError

    def boom(images, settings):
        raise VisionError("The photo-reading service is busy (rate limit).", 429)
    monkeypatch.setattr(live, "transcribe", boom)
    monkeypatch.setattr("builtins.input", lambda prompt="": pytest.fail("must not prompt after failure"))
    assert live.main([SAMPLE]) == 1
    assert "FAILED" in capsys.readouterr().out


# ---- A11Y-1: Teacher-view step table scrolls horizontally but was not keyboard-focusable
# (axe-core "scrollable-region-focusable", serious) ------------------------------------------

def test_teacher_table_scroll_region_is_keyboard_focusable():
    js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    assert '<div class="table-scroll" tabindex="0" role="region" aria-label=' in js
