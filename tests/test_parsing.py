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
