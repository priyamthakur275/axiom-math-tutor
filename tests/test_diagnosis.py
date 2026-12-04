"""Error localisation on a representative set of Class 10 problems."""

import pytest

from app.math_engine.diagnosis import LineInput, diagnose


def run(q, task, lines, conf=None):
    conf = conf or [1.0] * len(lines)
    return diagnose(q, task, [LineInput(t, c) for t, c in zip(lines, conf, strict=True)])


@pytest.mark.parametrize("q,task,lines,line,etype", [
    # linear equations
    ("5x - 7 = 3x + 9", "solve", ["5x - 3x = 9 - 7", "2x = 2", "x = 1"], 1, "transposition_sign"),
    ("5x - 7 = 3x + 9", "solve", ["5x - 3x = 9 + 7", "2x = 17", "x = 17/2"], 2, "arithmetic_slip"),
    ("3(x+2) = 21", "solve", ["3x + 2 = 21", "3x = 19"], 1, "distribution_first_term_only"),
    ("2x - (x - 3) = 10", "solve", ["2x - x - 3 = 10", "x = 13"], 1, "negative_distribution"),
    ("2x = 16", "solve", ["x = 32"], 1, "inverse_operation"),
    ("x/3 = 4", "solve", ["x = 4"], 1, "one_side_only"),
    ("x/3 = 4/5", "solve", ["4x = 15"], 1, "cross_multiplication"),
    ("2x + 4 = 10", "solve", ["x + 4 = 5", "x = 1"], 1, "partial_division"),
    ("3x - 6 = 12", "solve", ["x - 6 = 4", "x = 10"], 1, "partial_division"),
    ("2x + 4 = 10", "solve", ["2x + 2 = 5"], 1, "partial_division"),
    ("12 = 4x + 8", "solve", ["3 = x + 8", "x = -5"], 1, "partial_division"),
    # quadratics
    ("x^2 = 5x", "solve", ["x = 5"], 1, "divide_by_variable"),
    ("x(x - 2) = 3(x - 2)", "solve", ["x = 3"], 1, "divide_by_variable"),
    ("x^2 = 49", "solve", ["x = 7"], 1, "missing_plus_minus"),
    ("x^2 - 5x + 6 = 0", "solve", ["(x-2)(x-3) = 0", "x = 2"], 2, "lost_solution"),
    ("x/(x-2) = 2/(x-2)", "solve", ["x = 2"], 1, "domain_violation"),
    # expressions
    ("(x+3)^2", "simplify", ["x^2 + 9"], 1, "square_of_sum"),
    ("(x-4)^2", "simplify", ["x^2 - 16"], 1, "square_of_sum"),
    ("2/3 + 1/4", "evaluate", ["3/7"], 1, "fraction_addition"),
    ("x^2 * x^3", "simplify", ["x^6"], 1, "exponent_product"),
    ("(x^2)^3", "simplify", ["x^5"], 1, "power_of_power"),
    ("7 - (x - 4)", "simplify", ["7 - x - 4", "3 - x"], 1, "negative_distribution"),
])
def test_first_error_is_localised_and_classified(q, task, lines, line, etype):
    d = run(q, task, lines)
    assert d.first_error is not None
    assert d.first_error.line == line
    assert d.first_error.type == etype
    assert d.final_status == "wrong"


def test_correct_solution_has_no_error():
    d = run("5x - 7 = 3x + 9", "solve", ["5x - 3x = 9 + 7", "2x = 16", "x = 8"])
    assert d.first_error is None and d.final_status == "correct"
    assert all(s.status in ("given", "valid") for s in d.steps)


def test_unconventional_but_valid_route_is_accepted():
    # moves the x-terms right and numbers left — unusual, but every step is valid
    d = run("5x - 7 = 3x + 9", "solve", ["-7 - 9 = 3x - 5x", "-16 = -2x", "8 = x"])
    assert d.first_error is None and d.final_status == "correct"


def test_factorisation_route_and_zero_product():
    d = run("x^2 - 5x + 6 = 0", "solve", ["(x - 2)(x - 3) = 0", "x = 2 or x = 3"])
    assert d.final_status == "correct"
    assert d.steps[1].rule == "factorised"


def test_quadratic_formula_style_answer_accepted():
    d = run("x^2 - 2 = 0", "solve", ["x^2 = 2", "x = ±sqrt(2)"])
    assert d.final_status == "correct"


def test_carried_forward_vs_independent_second_error():
    carried = run("5x - 7 = 3x + 9", "solve", ["5x - 3x = 9 - 7", "2x = 2", "x = 1"])
    assert [s.status for s in carried.steps[2:]] == ["carried_forward", "carried_forward"]
    assert carried.other_errors == []
    two = run("5x - 7 = 3x + 9", "solve", ["5x - 3x = 9 - 7", "2x = 3", "x = 3/2"])
    assert two.first_error.line == 1 and two.other_errors == [2]


def test_incomplete_work_is_not_called_wrong():
    d = run("x^2 - 5x + 6 = 0", "solve", ["(x-2)(x-3) = 0"])
    assert d.first_error is None and d.final_status == "incomplete"


def test_unreadable_line_is_flagged_not_guessed():
    d = run("5x - 7 = 3x + 9", "solve", ["5x - 3x = 9 ? 7", "2x = 16", "x = 8"])
    assert d.steps[1].status == "unreadable"
    assert any("could not be read" in w for w in d.warnings)


def test_low_confidence_line_lowers_diagnosis_confidence():
    d = run("5x - 7 = 3x + 9", "solve", ["5x - 3x = 9 - 7", "2x = 2"], conf=[0.5, 0.9])
    assert d.first_error.confidence == "low"
    assert d.warnings


def test_crossed_out_line_is_ignored():
    d = diagnose("5x - 7 = 3x + 9", "solve", [LineInput("5x - 3x = 9 - 7", crossed_out=True),
                                                LineInput("5x - 3x = 9 + 7"), LineInput("x = 8")])
    assert d.first_error is None and d.steps[1].status == "skipped"


def test_two_variable_equation_is_reported_as_unsupported():
    d = run("2x + 3y = 7", "solve", ["2x = 7 - 3y"])
    assert d.final_status == "unsupported" and "one unknown" in d.unsupported_reason


def test_bad_question_is_reported():
    d = run("5x - = 3", "solve", ["x = 1"])
    assert d.final_status == "unsupported"


def test_fix_evidence_never_claims_wrong_step_is_right():
    d = run("x^2 = 5x", "solve", ["x = 5"])
    assert d.first_error.evidence["fixed_tex"] == r"x \left(x - 5\right) = 0"
    assert d.true_answer == "0, 5"
