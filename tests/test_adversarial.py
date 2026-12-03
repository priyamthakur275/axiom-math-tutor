"""Regression tests for weaknesses found in the independent audit."""

import os
import time

import pytest

from app.math_engine.diagnosis import LineInput, diagnose
from app.math_engine.parsing import ParseError, parse_line
from app.tutor.session import _reveals_answer, create_session

# ---- security: parse_expr uses eval(); nothing but maths may reach it -------------

@pytest.mark.parametrize("payload", [
    "__import__('os').system('touch /tmp/margin_pwned')",
    "x.__class__",
    "lambda: 1",
    "exec('1')",
    "open('/etc/passwd')",
    "[x for x in range(9)]",
    "x == 3",
    "2 // 3",
    "{1: 2}",
    "x; import os",
])
def test_code_injection_is_rejected_before_parsing(payload, tmp_path):
    marker = "/tmp/margin_pwned"
    if os.path.exists(marker):
        os.remove(marker)
    with pytest.raises(ParseError):
        parse_line(payload)
    assert not os.path.exists(marker)


def test_letter_runs_become_products_not_names():
    # 'os', 'lambda' etc. can only ever become products of one-letter symbols
    assert str(parse_line("lambda = 1").lhs).count("*") >= 1


# ---- resource exhaustion ------------------------------------------------------------

@pytest.mark.parametrize("bad", ["9^9^9^9 = x", "x^1000000 = 1", "x = 99999999999999999999", "x^x = 4",
                                 "(" * 60 + "x" + ")" * 60 + " = 1"])
def test_expensive_inputs_are_rejected_quickly(bad):
    t0 = time.time()
    with pytest.raises(ParseError):
        parse_line(bad)
    assert time.time() - t0 < 1


def test_high_degree_equation_is_unsupported_not_slow():
    t0 = time.time()
    d = diagnose("x^9 - x = 0", "solve", [LineInput("x(x^8 - 1) = 0")])
    assert d.final_status == "unsupported" and time.time() - t0 < 2


def test_functions_are_unsupported():
    d = diagnose("sin(x) = 0", "solve", [LineInput("x = 0")])
    assert d.final_status in ("unsupported", "unverified")


def test_ambiguous_division_asks_for_brackets():
    with pytest.raises(ParseError, match="ambiguous"):
        parse_line("1/2x = 3")


# ---- mathematical edge cases ----------------------------------------------------------

def test_identity_does_not_crash():
    d = diagnose("2x + 1 = 2x + 1", "solve", [LineInput("0 = 0")])
    assert d.final_status == "correct"


def test_contradiction_is_a_valid_conclusion():
    d = diagnose("2x + 1 = 2x + 3", "solve", [LineInput("0 = 2")])
    assert d.final_status == "correct" and d.true_answer == "no solution"


def test_extraneous_root_from_squaring():
    d = diagnose("sqrt(x) = -2", "solve", [LineInput("x = 4")])
    assert d.first_error.type == "gained_solution"


def test_no_real_roots_gained_solution():
    d = diagnose("x^2 + 1 = 0", "solve", [LineInput("x = 1")])
    assert d.first_error.type == "gained_solution"


def test_two_cancelling_errors_flagged_even_though_answer_is_right():
    d = diagnose("5x - 7 = 3x + 9", "solve", [LineInput(t) for t in ("5x - 3x = 9 - 7", "2x = 16", "x = 8")])
    assert d.final_status == "right_answer_wrong_working"
    assert d.first_error.line == 1 and d.other_errors == [2]


@pytest.mark.parametrize("q,lines", [
    ("x/2 + x/3 = 5", ["(3x + 2x)/6 = 5", "5x = 30", "x = 6"]),
    ("1/x + 1/x = 1", ["2/x = 1", "x = 2"]),
    ("(x+1)/2 = 3", ["x + 1 = 6", "x = 5"]),
    ("3x = 12", ["x = 12/3", "x = 4"]),
    ("2(x - 3) = 4", ["x - 3 = 2", "x = 5"]),
    ("x^2 - 9 = 0", ["(x + 3)(x - 3) = 0", "x = -3 or x = 3"]),
    ("x^2 + 2x - 8 = 0", ["x = (-2 ± sqrt(36))/2", "x = 2 or x = -4"]),
])
def test_valid_alternative_methods_accepted(q, lines):
    assert diagnose(q, "solve", [LineInput(t) for t in lines]).final_status == "correct"


def test_rational_equation_with_excluded_value():
    d = diagnose("x/(x - 2) = 2/(x - 2)", "solve", [LineInput("x = 2")])
    assert d.true_answer == "no solution" and d.first_error.type == "domain_violation"


# ---- tutoring: no answer leakage, even at the last hint level ---------------------------

@pytest.mark.parametrize("q,line,answer_bits", [
    ("x/3 = 4", "x = 4", ["x = 12"]),
    ("x^2 = 49", "x = 7", [r"x = \pm 7", "x = -7"]),
    ("2x = 16", "x = 32", ["x = 8"]),
    ("3(x + 2) = 21", "3x + 2 = 21", ["x = 5"]),
])
def test_hint_ladder_never_prints_final_answer(q, line, answer_bits):
    s = create_session(q, "solve", [{"text": line}], "en", "typed")
    for _ in range(5):
        s.handle({"type": "hint"})
    text = " ".join(t["text"] for t in s.turns if t["role"] == "tutor")
    for bit in answer_bits:
        assert bit not in text


def test_reveals_answer_detector():
    assert _reveals_answer("x = 12") and _reveals_answer(r"x = \pm 7")
    assert not _reveals_answer(r"x \left(x - 5\right) = 0")


def test_right_answer_wrong_working_message():
    s = create_session("5x - 7 = 3x + 9", "solve",
                       [{"text": "5x - 3x = 9 - 7"}, {"text": "2x = 16"}, {"text": "x = 8"}], "en", "typed")
    assert "happens to be right" in s.turns[0]["text"]
