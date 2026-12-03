import pytest
import sympy as sp

from app.math_engine.parsing import ParseError, normalise, parse_answer, parse_line

x = sp.Symbol("x", real=True)


@pytest.mark.parametrize("raw,expected", [
    ("5x − 7 = 3x + 9", "5x - 7 = 3x + 9"),
    ("x² = 5x", "x^2 = 5x"),
    ("∴ x = 8", "x = 8"),
    ("Step 2: 2x = 16", "2x = 16"),
    ("2 × 3 ÷ 4", "2 * 3 / 4"),
])
def test_normalise_cleans_handwriting_artifacts(raw, expected):
    assert normalise(raw) == expected


def test_decimal_is_exact_rational():
    assert parse_line("x = 0.5").rhs == sp.Rational(1, 2)


def test_minus_before_bracket_keeps_structure():
    line = parse_line("-(x - 3)")
    assert isinstance(line.expr, sp.Mul)  # not silently distributed


@pytest.mark.parametrize("text,roots", [
    ("x = 2 or x = 3", {2, 3}),
    ("x = 2, 3", {2, 3}),
    ("x = ±3", {3, -3}),
    ("x = 0 or x - 5 = 0", {0, 5}),
])
def test_answer_lines(text, roots):
    line = parse_line(text)
    assert line.kind == "roots"
    assert set(line.roots) == roots


@pytest.mark.parametrize("bad", ["2x + ? = 7", "", "x > 3", "= "])
def test_unreadable_lines_raise(bad):
    with pytest.raises(ParseError):
        parse_line(bad)


def test_parse_answer_words():
    assert parse_answer("plus 7") == 7
    assert parse_answer("minus 7") == -7
    assert parse_answer("x = 5") == 5


@pytest.mark.parametrize("raw,expected", [
    ("c) 6x + 5 - x = 6x - 4", "6x + 5 - x = 6x - 4"),
    ("Sol. (5y + 49y)/(7) = (4y - 30)/(5)", "(5y + 49y)/(7) = (4y - 30)/(5)"),
    ("Sol:- 10x - 15 = 5", "10x - 15 = 5"),
    ("Sol. -2x = 4", "-2x = 4"),
    ("Sol: -2x = 4", "-2x = 4"),
    ("Ans. x = 5", "x = 5"),
])
def test_normalise_strips_notebook_item_and_solution_prefixes(raw, expected):
    assert normalise(raw) == expected


@pytest.mark.parametrize("text,expected_rhs", [
    ("x = 2 (6)/(11)", sp.Rational(28, 11)),
    ("x = -2 6/11", sp.Rational(-28, 11)),
    ("x = -2 (6)/(11)", sp.Rational(-28, 11)),
    ("x = 1 1/15", sp.Rational(16, 15)),
    ("x = 3 - 1 1/2", sp.Rational(3, 2)),
    ("x = 2*(6/11)", sp.Rational(12, 11)),
    ("x = 2(6)/(11)", sp.Rational(12, 11)),
])
def test_mixed_fraction_parsing_vs_multiplication(text, expected_rhs):
    from app.math_engine.parsing import evaluate

    line = parse_line(text)
    assert line.kind == "equation"
    assert sp.simplify(evaluate(line.rhs) - expected_rhs) == 0


def test_mixed_fraction_does_not_mangle_variable_fraction():
    from app.math_engine.parsing import evaluate

    line = parse_line("2 (x)/(11)")
    assert sp.simplify(evaluate(line.expr) - 2 * x / 11) == 0


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("(x) + 3 = 7", "(x) + 3 = 7"),
        ("(y) = 2", "(y) = 2"),
        ("(z) - 1 = 0", "(z) - 1 = 0"),
        ("x) 2x = 4", "x) 2x = 4"),
        ("(c) 2x = 4", "2x = 4"),
        ("b) 2x = 4", "2x = 4"),
    ],
)
def test_bracketed_variables_are_not_stripped_as_item_labels(raw, expected):
    assert normalise(raw) == expected


@pytest.mark.parametrize(
    "raw, expected, expected_kind",
    [
        ("Q1. 2x + 4 = 10", "2x + 4 = 10", "equation"),
        ("Q1) 2x + 4 = 10", "2x + 4 = 10", "equation"),
        ("Q: 2x + 4 = 10", "2x + 4 = 10", "equation"),
        ("Q) Solve: 2x + 4 = 10", "2x + 4 = 10", "equation"),
        ("Solve: 3(x + 2) = 15", "3(x + 2) = 15", "equation"),
        ("Simplify: (x + 2)^2", "(x + 2)^2", "expression"),
        ("q + 1 = 3", "q + 1 = 3", "equation"),
        ("q = 5", "q = 5", "equation"),
    ],
)
def test_question_and_task_prefixes_normalised_without_mangling_variable_q(raw, expected, expected_kind):
    assert normalise(raw) == expected
    assert parse_line(raw).kind == expected_kind
