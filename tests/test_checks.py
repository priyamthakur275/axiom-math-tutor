"""Every understanding-check question must have a mathematically correct answer key."""

import pytest

from app.math_engine.diagnosis import LineInput, diagnose
from app.tutor.checks import grade, make_check

TYPES = ["transposition_sign", "sign_slip", "arithmetic_slip", "invalid_step", "gained_solution",
         "negative_distribution", "distribution_first_term_only", "square_of_sum", "fraction_addition",
         "exponent_product", "power_of_power", "one_side_only", "inverse_operation", "cross_multiplication",
         "divide_by_variable", "missing_plus_minus", "lost_solution", "partial_division"]


def _as_line(check, answer):
    if check.mode == "solve":
        vals = [v.strip() for v in answer.strip("[]").split(",")]
        return "y = " + " or y = ".join(vals)
    return answer


@pytest.mark.parametrize("etype", TYPES)
@pytest.mark.parametrize("difficulty", ["near", "transfer"])
@pytest.mark.parametrize("seed", range(6))
def test_answer_key_is_correct_and_trap_is_wrong(etype, difficulty, seed):
    c = make_check(etype, difficulty, "en", seed)
    task = "solve" if c.mode == "solve" else "simplify"
    good = diagnose(c.problem, task, [LineInput(_as_line(c, c.expected))])
    assert good.final_status == "correct", (c.problem, c.expected)
    if c.trap:
        bad = diagnose(c.problem, task, [LineInput(_as_line(c, c.trap))])
        assert bad.final_status == "wrong", (c.problem, c.trap)


def test_grade_detects_trap_answer():
    c = make_check("divide_by_variable", "near", "en", 1)
    verdict, note = grade(c, "y = " + c.trap.strip("[]"), None)
    assert verdict == "trap" and "y = 0" in note


def test_grade_requires_expanded_form():
    c = make_check("square_of_sum", "near", "en", 0)
    n = c.problem.split("+")[1].split(")")[0].strip()
    verdict, _ = grade(c, f"(y + {n})^2", None)
    assert verdict == "form"


def test_grade_unreadable_and_choice():
    c = make_check("transposition_sign", "near", "en", 0)
    assert grade(c, "y = ?", None)[0] == "unreadable"
    ch = make_check("domain_violation", "near", "en", 0)
    assert grade(ch, None, 1)[0] == "correct"
    assert grade(ch, None, 0)[0] == "wrong"


def test_hindi_prompt():
    assert "ज्ञात" in make_check("transposition_sign", "near", "hi", 0).prompt
