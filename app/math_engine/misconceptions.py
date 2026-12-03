"""A small library of *known wrong rules* that Class 10 students apply.

How it is used: to explain an invalid step P -> C, we apply each wrong rule to
P ourselves. If "P with the wrong rule applied" is equivalent to what the
student wrote (C), we have strong, checkable evidence of *which* misconception
produced the step. This is a "bug library" approach (as in classic
intelligent-tutoring research) — the LLM is not asked to guess the mistake.

All functions work on *unevaluated* SymPy trees so we can see the structure
(``3(x+2)`` as a product) the student started from.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

import sympy as sp

from .parsing import evaluate

Path = tuple[int, ...]


@dataclass
class Variant:
    """P with one wrong rule applied at one place."""

    rule: str
    new_expr: sp.Expr
    evidence: dict[str, str] = field(default_factory=dict)
    path: Path = ()


# --------------------------------------------------------------------------
# tree helpers


def walk(expr: sp.Expr, path: Path = ()) -> Iterator[tuple[Path, sp.Expr]]:
    yield path, expr
    for i, arg in enumerate(expr.args):
        if isinstance(arg, sp.Expr):
            yield from walk(arg, path + (i,))


def replace_at(expr: sp.Expr, path: Path, new: sp.Expr) -> sp.Expr:
    if not path:
        return new
    args = list(expr.args)
    args[path[0]] = replace_at(args[path[0]], path[1:], new)
    try:
        return expr.func(*args, evaluate=False)
    except TypeError:
        return expr.func(*args)


def add_terms(expr: sp.Expr) -> list[sp.Expr]:
    """Terms of a sum, flattening nested unevaluated Adds."""
    if isinstance(expr, sp.Add):
        out: list[sp.Expr] = []
        for a in expr.args:
            out.extend(add_terms(a))  # type: ignore[arg-type]
        return out
    return [expr]


def mul_factors(expr: sp.Expr) -> list[sp.Expr]:
    if isinstance(expr, sp.Mul):
        out: list[sp.Expr] = []
        for a in expr.args:
            out.extend(mul_factors(a))  # type: ignore[arg-type]
        return out
    return [expr]


def coeff_times_bracket(node: sp.Expr) -> tuple[sp.Expr, sp.Expr] | None:
    """Recognise k*(a + b + ...) and return (k, bracket)."""
    if not isinstance(node, sp.Mul):
        return None
    factors = mul_factors(node)
    brackets = [f for f in factors if isinstance(f, sp.Add)]
    if len(brackets) != 1:
        return None
    others = [f for f in factors if f is not brackets[0]]
    k = evaluate(sp.Mul(*others)) if others else sp.Integer(1)
    if k == 1 or any(isinstance(f, sp.Pow) and f.exp.is_negative for f in others):
        return None
    return k, brackets[0]


def tex(e: sp.Expr) -> str:
    return sp.latex(evaluate(e))


def _v(path: Path, rule: str, new_expr: sp.Expr, evidence: dict[str, str]) -> Variant:
    return Variant(rule, new_expr, dict(evidence), path)


def render_terms(terms: list) -> str:
    """Join terms with + / - in the given order (keeps the student's order)."""
    out = ""
    for i, t in enumerate(terms):
        piece = t if isinstance(t, str) else sp.latex(t)
        if i == 0:
            out = piece
        elif piece.startswith("-"):
            out += " - " + piece[1:].lstrip()
        else:
            out += " + " + piece
    return out or "0"


def _signed_sum(a: sp.Expr, b: sp.Expr) -> str:
    bt = sp.latex(b)
    return f"{sp.latex(a)} - {bt[1:]}" if bt.startswith("-") else f"{sp.latex(a)} + {bt}"


def _bracket_tex(k: sp.Expr, bracket: sp.Expr) -> str:
    inner = sp.latex(evaluate(bracket))
    if k == -1:
        return rf"-\left({inner}\right)"
    return rf"{sp.latex(k)}\left({inner}\right)"


# --------------------------------------------------------------------------
# wrong rules on expressions


def expression_variants(expr: sp.Expr) -> Iterator[Variant]:
    """Every way a single known misconception could be applied inside expr."""
    for path, node in walk(expr):
        # 1. distributing over a bracket wrongly ------------------------------
        found = coeff_times_bracket(node)
        if found:
            k, bracket = found
            terms = add_terms(bracket)
            if len(terms) >= 2:
                ev = {
                    "bracket": _bracket_tex(k, bracket),
                    "factor": sp.latex(k),
                    "first": tex(terms[0]),
                    "last": tex(terms[-1]),
                    "correct_last": sp.latex(evaluate(k * terms[-1])),
                }
                shown = [evaluate(k * t) for t in terms[:-1]]
                ev["blank_tex"] = f"{ev['bracket']} = " + render_terms([*shown, r"\square"])
                ev["blank_expected"] = str(evaluate(k * terms[-1]))
                first_only = k * terms[0] + sp.Add(*terms[1:])
                if k.is_number and k.is_negative:
                    yield _v(path, "negative_distribution", replace_at(expr, path, first_only), ev)
                    sign_lost = k * terms[0] + sp.Add(*[abs(k) * t for t in terms[1:]])
                    yield _v(path, "negative_distribution", replace_at(expr, path, sign_lost), ev)
                else:
                    yield _v(path, "distribution_first_term_only", replace_at(expr, path, first_only), ev)
        # 2. (a + b)^2 = a^2 + b^2 ------------------------------------------
        if isinstance(node, sp.Pow) and isinstance(node.base, sp.Add) and node.exp == 2:
            terms = add_terms(node.base)
            if len(terms) == 2:
                a, b = (evaluate(t) for t in terms)
                cross = sp.latex(evaluate(2 * a * b))
                subs = {sym: 1 for sym in (a + b).free_symbols}
                ev = {"square": tex(node), "a": sp.latex(a), "b": sp.latex(b), "middle": cross,
                      "middle_expr": str(evaluate(2 * a * b)),
                      "test_point": ", ".join(f"{sp.latex(k)} = 1" for k in subs) or "",
                      "test_square": sp.latex((a + b) ** 2), "test_value": str((a + b).subs(subs) ** 2),
                      "test_wrong": str((a**2 + b**2).subs(subs)),
                      "test_square_num": rf"\left({_signed_sum(a.subs(subs), b.subs(subs))}\right)^2"}
                ev["blank_tex"] = f"{ev['square']} = {sp.latex(a**2)} + \\square + {sp.latex(b**2)}"
                ev["blank_expected"] = ev["middle_expr"]
                yield _v(path, "square_of_sum", replace_at(expr, path, a**2 + b**2), ev)
                sign = -1 if (b.could_extract_minus_sign()) else 1
                yield _v(path, "square_of_sum", replace_at(expr, path, a**2 + sign * b**2), ev)
        # 3. a/b + c/d = (a+c)/(b+d) -----------------------------------------
        if isinstance(node, sp.Add):
            fracs = []
            for i, t in enumerate(node.args):
                num, den = sp.fraction(evaluate(t))  # type: ignore[arg-type]
                if den != 1 and den.is_number:
                    fracs.append((i, num, den))
            if len(fracs) >= 2:
                (i1, a, b), (i2, c, d) = fracs[0], fracs[1]
                wrong = (a + c) / (b + d)
                rest = [node.args[j] for j in range(len(node.args)) if j not in (i1, i2)]
                new_node = sp.Add(wrong, *rest)
                ev = {"f1": sp.latex(a / b), "f2": sp.latex(c / d), "b": sp.latex(b), "d": sp.latex(d),
                      "lcm": str(sp.ilcm(int(b), int(d))) if b.is_integer and d.is_integer else ""}
                if ev["lcm"]:
                    ev["scaled_num"] = str(a * (int(ev["lcm"]) // int(b)))
                    ev["blank_tex"] = rf"{ev['f1']} = \frac{{\square}}{{{ev['lcm']}}}"
                    ev["blank_expected"] = ev["scaled_num"]
                yield _v(path, "fraction_addition", replace_at(expr, path, new_node), ev)
        # 4. x^a * x^b = x^(a*b) --------------------------------------------
        if isinstance(node, sp.Mul):
            pows = [f for f in mul_factors(node) if isinstance(f, sp.Pow) and f.base.is_Symbol]
            for i in range(len(pows)):
                for j in range(i + 1, len(pows)):
                    p, q = pows[i], pows[j]
                    if p.base == q.base:
                        others = [f for f in mul_factors(node) if f is not p and f is not q]
                        wrong = sp.Mul(*others) * p.base ** (p.exp * q.exp)
                        ev = {"base": sp.latex(p.base), "m": sp.latex(p.exp), "n": sp.latex(q.exp),
                              "correct": sp.latex(p.exp + q.exp)}
                        ev["blank_tex"] = rf"{sp.latex(p)} \cdot {sp.latex(q)} = {ev['base']}^{{\square}}"
                        ev["blank_expected"] = str(p.exp + q.exp)
                        yield _v(path, "exponent_product", replace_at(expr, path, wrong), ev)
        # 5. (x^a)^b = x^(a+b) ------------------------------------------------
        if isinstance(node, sp.Pow) and isinstance(node.base, sp.Pow) and node.base.base.is_Symbol:
            inner = node.base
            wrong = inner.base ** (inner.exp + node.exp)
            ev = {"base": sp.latex(inner.base), "m": sp.latex(inner.exp), "n": sp.latex(node.exp),
                  "correct": sp.latex(inner.exp * node.exp)}
            ev["blank_tex"] = rf"{tex(node)} = {ev['base']}^{{\square}}"
            ev["blank_expected"] = str(inner.exp * node.exp)
            yield _v(path, "power_of_power", replace_at(expr, path, wrong), ev)
