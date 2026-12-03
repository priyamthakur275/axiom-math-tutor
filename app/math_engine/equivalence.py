"""Exact (symbolic) equivalence checks between lines of work.

Two equations are *equivalent* when they have exactly the same solution set
over the real numbers. That is the textbook definition, and it is what makes
the checker accept any valid route to the answer, not just one "model" method.

Two expressions are equivalent when their difference simplifies to 0.
We never use numerical sampling to decide equivalence.
"""

from __future__ import annotations

import sympy as sp

from .parsing import ParsedLine, evaluate

MAX_DEGREE = 4


class Unverifiable(Exception):
    """The engine cannot decide (e.g. SymPy cannot solve the equation)."""


def equation_difference(line: ParsedLine) -> sp.Expr:
    """lhs - rhs, fully evaluated (combined over a common denominator)."""
    assert line.lhs is not None and line.rhs is not None
    return sp.together(evaluate(line.lhs) - evaluate(line.rhs))


def solution_set(line: ParsedLine, var: sp.Symbol) -> sp.Set:
    """Real solution set of an equation / answer line in ``var``."""
    if line.kind == "roots":
        if line.variable is not None and line.variable != var:
            raise Unverifiable(f"answer is about {line.variable}, expected {var}")
        return sp.FiniteSet(*line.roots)
    if line.kind != "equation":
        raise Unverifiable("not an equation")
    diff = equation_difference(line)
    extra = diff.free_symbols - {var}
    if extra:
        raise Unverifiable(f"contains other letters: {sorted(map(str, extra))}")
    if not diff.free_symbols:
        # a statement like "5 = 5" (always true) or "0 = 3" (never true)
        return sp.S.Reals if sp.simplify(diff) == 0 else sp.S.EmptySet
    num = sp.fraction(diff)[0]
    if num.is_polynomial(var) and sp.degree(num, var) > MAX_DEGREE:
        raise Unverifiable(f"equations above degree {MAX_DEGREE} are outside what I check")
    if not num.is_polynomial(var) and any(
            isinstance(f, sp.Function) for f in sp.preorder_traversal(diff)):
        raise Unverifiable("functions like sin or log are not supported")
    # solveset respects denominators, so x = 2 is removed from x/(x-2) = 2/(x-2)
    result = sp.solveset(sp.Eq(evaluate(line.lhs), evaluate(line.rhs)), var, sp.S.Reals)  # type: ignore[arg-type]
    if isinstance(result, sp.ConditionSet):
        raise Unverifiable("equation is outside what the checker can solve")
    return result


def sets_equal(a: sp.Set, b: sp.Set) -> bool:
    if a == b:
        return True
    try:
        return bool(sp.simplify(sp.Complement(a, b)) == sp.S.EmptySet and
                    sp.simplify(sp.Complement(b, a)) == sp.S.EmptySet)
    except Exception:
        return False


def expressions_equal(a: sp.Expr, b: sp.Expr) -> bool:
    diff = evaluate(a) - evaluate(b)
    if diff == 0:
        return True
    simplified = sp.simplify(sp.together(sp.expand(diff)))
    return bool(simplified == 0)


def lines_equivalent(prev: ParsedLine, curr: ParsedLine, mode: str, var: sp.Symbol | None) -> bool:
    """Is ``curr`` a valid consequence-and-equivalent of ``prev``?"""
    if mode == "simplify":
        if prev.expr is None or curr.expr is None:
            raise Unverifiable("expected an expression")
        return expressions_equal(prev.expr, curr.expr)
    if var is None:
        raise Unverifiable("no variable to solve for")
    return sets_equal(solution_set(prev, var), solution_set(curr, var))


def is_solved_form(line: ParsedLine, var: sp.Symbol | None) -> bool:
    """'x = 8', 'x = 0 or x = 5', 'x = ±3' count as final answers."""
    if line.kind == "roots":
        return True
    if line.kind != "equation" or var is None:
        return False
    lhs, rhs = evaluate(line.lhs), evaluate(line.rhs)  # type: ignore[arg-type]
    if not lhs.free_symbols and not rhs.free_symbols:
        return True  # "0 = 2" (no solution) or "0 = 0" (every number) is a conclusion
    return (lhs == var and not rhs.free_symbols) or (rhs == var and not lhs.free_symbols)


def describe_set(s: sp.Set) -> str:
    if s == sp.S.Reals:
        return "every real number"
    if s == sp.S.EmptySet:
        return "no solution"
    if isinstance(s, sp.FiniteSet):
        return ", ".join(sp.latex(v) for v in sorted(s, key=lambda v: float(v)))
    return sp.latex(s)
