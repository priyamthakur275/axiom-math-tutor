"""Regressions for defects found during the live-validation pass (Dec 2026)."""

import pytest

from app.math_engine.diagnosis import LineInput, diagnose
from app.tutor.session import create_session

# Defect LV-1: "move a term across '=' without changing its sign AND combine in the same step"
# (4x - 8 = 12 -> 4x = 4) was labelled arithmetic_slip with HIGH confidence, and the first hint
# told the student "your method is right" — wrong teaching for a sign misconception.

@pytest.mark.parametrize("q,lines,line", [
    ("4(x - 2) = 12", ["4x - 8 = 12", "4x = 4"], 2),           # synthetic-crossed-out-correction fixture
    ("2x + 5 = 11", ["2x = 16", "x = 8"], 1),
    ("3x - 7 = 11", ["3x = 4"], 1),
    ("5x = 2x + 9", ["7x = 9"], 1),                            # variable term moved without sign change
])
def test_combined_move_without_sign_change_is_transposition(q, lines, line):
    d = diagnose(q, "solve", [LineInput(t) for t in lines])
    assert d.first_error.line == line
    assert d.first_error.type == "transposition_sign"
    assert d.first_error.confidence == "medium"            # moved term is not visible -> not "high"
    assert "arithmetic_slip" in d.first_error.alternatives  # the other explanation is recorded honestly


def test_crossed_out_fixture_ground_truth():
    d = diagnose("4(x - 2) = 12", "solve", [LineInput("4x - 2 = 12", crossed_out=True),
                                             LineInput("4x - 8 = 12"), LineInput("4x = 4")])
    assert d.steps[1].status == "skipped" and d.first_error.line == 3
    assert d.first_error.type == "transposition_sign"


def test_combined_move_hint_does_not_claim_method_is_right():
    s = create_session("2x + 5 = 11", "solve", [{"text": "2x = 16"}], "en", "typed")
    first_hint = [t for t in s.turns if t["kind"] == "hint"][0]["text"]
    assert "method" not in first_hint.lower()
    assert "combined" in first_hint and "$5$" in first_hint


def test_combined_move_full_repair_flow():
    s = create_session("2x + 5 = 11", "solve", [{"text": "2x = 16"}], "en", "typed")
    s.handle({"type": "probe_answer", "option": 1})          # "its sign changes"
    s.handle({"type": "line", "text": "2x = 11 - 5"})
    assert s.fixed == {1: "2x = 11 - 5"}
    s.handle({"type": "hint"})  # in FINISHING: next-step nudge, no answer
    assert "x = 3" not in " ".join(t["text"] for t in s.turns if t["role"] == "tutor")


def test_combined_move_scaffold_blank_is_checkable():
    s = create_session("2x + 5 = 11", "solve", [{"text": "2x = 16"}], "en", "typed")
    for _ in range(3):
        s.handle({"type": "hint"})
    assert s.level == 4 and r"\square" in s.turns[-1]["text"]
    s.handle({"type": "probe_answer", "text": "-5"})
    assert s.stats.probes_right == 1


@pytest.mark.parametrize("q,lines", [
    ("5x - 7 = 3x + 9", ["5x - 3x = 9 + 7", "2x = 17"]),      # genuine slip: 9 + 7 = 17
    ("2x + 5 = 11", ["2x = 7"]),                              # genuine slip: 11 - 5 = 7
])
def test_genuine_arithmetic_slips_still_arithmetic(q, lines):
    d = diagnose(q, "solve", [LineInput(t) for t in lines])
    assert d.first_error.type == "arithmetic_slip"


def test_visible_transposition_keeps_high_confidence():
    d = diagnose("3x - 4 = 2x + 6", "solve", [LineInput("3x - 2x = 6 - 4")])
    assert d.first_error.type == "transposition_sign" and d.first_error.confidence == "high"


# Defect LV-2: scripts/live_vision_check.py crashed with EOFError after a successful (possibly
# billed) live call when run without a terminal, losing the diagnosis output.

def test_live_check_script_runs_non_interactively(monkeypatch, capsys):
    import io
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import scripts.live_vision_check as live
    from app.vision.transcriber import Transcription

    fake = Transcription(True, "solve", "Solve", "3(x + 2) = 21",
                         [{"text": "3x + 2 = 21", "confidence": 0.9, "crossed_out": False}], "", "mock")
    monkeypatch.setattr(live, "transcribe", lambda images, settings: fake)
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    sample = Path(__file__).resolve().parent.parent / "samples" / "synthetic-distribution-error.png"
    assert live.main([str(sample)]) == 0
    out = capsys.readouterr().out
    assert "NOT confirmed" in out and "distribution_first_term_only" in out


# Real web-photo corpus regressions (A03, A06)

def test_real_photo_a06_p3_mixed_fraction_error_and_valid_repair():
    bad = diagnose(
        "12x + 6 = x - 22",
        "solve",
        [
            LineInput("12x + 6 = x - 22"),
            LineInput("12x - x = -22 - 6"),
            LineInput("11x = -28"),
            LineInput("x = 2 (6)/(11)"),
        ],
    )
    assert bad.final_status == "wrong"
    assert bad.first_error is not None and bad.first_error.line == 4

    good = diagnose(
        "12x + 6 = x - 22",
        "solve",
        [
            LineInput("12x + 6 = x - 22"),
            LineInput("12x - x = -22 - 6"),
            LineInput("11x = -28"),
            LineInput("x = -2 6/11"),
        ],
    )
    assert good.final_status == "correct"


def test_real_photo_a06_p2_inverted_mixed_fraction_error():
    d = diagnose(
        "3(7x + 5) = 5(x + 6)",
        "solve",
        [
            LineInput("2) 3(7x+5)=5(x+6)"),
            LineInput("21x+15=5x+30"),
            LineInput("21x-5x=30-15"),
            LineInput("16x=15"),
            LineInput("x = 1 1/15"),
        ],
    )
    assert d.final_status == "wrong"
    assert d.first_error is not None and d.first_error.line == 5


def test_real_photo_a03_c_prefix_and_crossed_out_step():
    d = diagnose(
        "6x + 5 - x = 6x - 4",
        "solve",
        [
            LineInput("c) 6x + 5 - x = 6x - 4"),
            LineInput("5x + 5 = 6x - 4"),
            LineInput("5x - 6x = -4 - 5"),
            LineInput("-x = -9"),
            LineInput("...", crossed_out=True),
            LineInput("x = 9"),
        ],
    )
    assert d.final_status == "correct"
    assert d.steps[5].status == "skipped"
