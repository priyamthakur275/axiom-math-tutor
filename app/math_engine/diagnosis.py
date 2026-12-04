"""Reasoning reconstruction and error localisation.

Pipeline for one attempt
------------------------
1. Parse each line (question first, then the student's lines).
2. Walk the chain. Step k is *valid* when line k is equivalent to line k-1
   (same solution set / same value). The first invalid step is the
   **first error**. We keep walking to tell apart:
     * later steps that correctly follow from the mistake ("carried forward"),
     * a second, independent mistake.
3. Explain the first error with ``classify_step``: try the known wrong rules
   (misconceptions.py), sign flips, one-sided operations, root loss and
   arithmetic slips. Each explanation is *verified* by rebuilding the
   student's line from the previous one — so every label has evidence.
4. Compare the final line with the true answer of the question.

Nothing here calls an AI model.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

import sympy as sp

from .equivalence import (
    Unverifiable,
    describe_set,
    equation_difference,
    expressions_equal,
    is_solved_form,
    lines_equivalent,
    sets_equal,
    solution_set,
)
from .misconceptions import add_terms, expression_variants, render_terms, replace_at, walk
from .parsing import ParsedLine, ParseError, evaluate, parse_line

# category: "careless" (slip), "conceptual" (misconception), "reasoning"
ERROR_CATEGORY = {
    "transposition_sign": "careless",
    "sign_slip": "careless",
    "arithmetic_slip": "careless",
    "negative_distribution": "conceptual",
    "distribution_first_term_only": "conceptual",
    "square_of_sum": "conceptual",
    "fraction_addition": "conceptual",
    "exponent_product": "conceptual",
    "power_of_power": "conceptual",
    "one_side_only": "conceptual",
    "inverse_operation": "conceptual",
    "partial_division": "conceptual",
    "cross_multiplication": "conceptual",
    "divide_by_variable": "conceptual",
    "missing_plus_minus": "conceptual",
    "lost_solution": "reasoning",
    "gained_solution": "reasoning",
    "domain_violation": "conceptual",
    "invalid_step": "unclear",
}


@dataclass
class LineInput:
    text: str
    confidence: float = 1.0
    crossed_out: bool = False


@dataclass
class StepResult:
    index: int  # line number as shown to the student (1-based; 0 = question)
    text: str
    status: str  # given | valid | first_error | carried_forward | independent_error | unreadable | unverified | skipped
    rule: str = ""  # short description of the transformation
    confidence: float = 1.0
    solutions: str = ""
    note: str = ""


@dataclass
class ErrorFinding:
    line: int
    type: str
    category: str
    confidence: str  # high | medium | low
    evidence: dict[str, str] = field(default_factory=dict)
    alternatives: list[str] = field(default_factory=list)


@dataclass
class Diagnosis:
    mode: str  # solve | simplify
    variable: str | None
    steps: list[StepResult]
    first_error: ErrorFinding | None
    other_errors: list[int]
    final_status: str  # correct | wrong | incomplete | unverified | unsupported
    true_answer: str
    warnings: list[str] = field(default_factory=list)
    unsupported_reason: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------------------
# helpers


def _equation(lhs: sp.Expr, rhs: sp.Expr, raw: str = "") -> ParsedLine:
    return ParsedLine(raw, "equation", lhs=lhs, rhs=rhs)


def _equiv(a: ParsedLine, b: ParsedLine, mode: str, var: sp.Symbol | None) -> bool:
    try:
        return lines_equivalent(a, b, mode, var)
    except (Unverifiable, ValueError, TypeError, NotImplementedError):
        return False


def _has(e: sp.Expr, var: sp.Symbol | None) -> bool:
    return var is not None and var in evaluate(e).free_symbols


def describe_valid_step(prev: ParsedLine, curr: ParsedLine, mode: str, var: sp.Symbol | None) -> str:
    """Name the (valid) transformation the student performed."""
    if mode == "simplify":
        p, c = evaluate(prev.expr), evaluate(curr.expr)  # type: ignore[arg-type]
        if any(isinstance(n, sp.Pow) and isinstance(n.base, sp.Add) for _, n in walk(prev.expr)) and \
                sp.expand(c) == c:
            return "expanded brackets"
        if isinstance(c, sp.Mul) and any(isinstance(a, (sp.Add, sp.Pow)) for a in c.args) and sp.expand(p) == p:
            return "factorised"
        if c.is_number:
            return "calculated the value"
        return "simplified / collected like terms"
    if prev.kind == curr.kind == "equation" and evaluate(prev.lhs) == evaluate(curr.lhs) and \
            evaluate(prev.rhs) == evaluate(curr.rhs):  # type: ignore[arg-type]
        return "copied the equation"
    if curr.kind == "roots":
        return "used the zero-product rule / took square roots" if len(curr.roots) > 1 else "wrote the answer"
    if is_solved_form(curr, var):
        return f"isolated {var}"
    try:
        dp, dc = equation_difference(prev), equation_difference(curr)
        if dp == 0 or dc == 0:
            return "simplified both sides"
        ratio = sp.simplify(dc / dp)
    except Exception:
        return "rewrote the equation"
    if ratio.has(sp.nan, sp.zoo, sp.oo):
        return "rewrote the equation"
    lhs_c = evaluate(curr.lhs)  # type: ignore[arg-type]
    if isinstance(lhs_c, sp.Mul) and sum(isinstance(a, sp.Add) for a in lhs_c.args) >= 1 and \
            evaluate(curr.rhs) == 0:  # type: ignore[arg-type]
        return "factorised"
    if ratio.is_number:
        if ratio in (1, -1):
            return "moved terms across '=' / simplified both sides"
        if abs(ratio) > 1:
            return f"multiplied both sides by {sp.latex(abs(ratio))}"
        return f"divided both sides by {sp.latex(1 / abs(ratio))}"
    return "multiplied both sides by an expression (check it is not zero)"


# ---------------------------------------------------------------------------
# classification of an invalid step


def _sign_flip(prev: ParsedLine, curr: ParsedLine, mode: str, var: sp.Symbol | None) -> ErrorFinding | None:
    sides = [("lhs", curr.lhs), ("rhs", curr.rhs)] if mode == "solve" else [("expr", curr.expr)]
    prev_terms = {
        "lhs": [evaluate(t) for t in add_terms(prev.lhs)] if prev.lhs is not None else [],
        "rhs": [evaluate(t) for t in add_terms(prev.rhs)] if prev.rhs is not None else [],
    }
    for side, expr in sides:
        if expr is None:
            continue
        terms = add_terms(expr)
        if len(terms) == 1 and mode == "simplify":
            continue
        for i, term in enumerate(terms):
            flipped = [(-t if j == i else t) for j, t in enumerate(terms)]
            new_side = sp.Add(*flipped)
            if mode == "solve":
                cand = _equation(new_side if side == "lhs" else curr.lhs,  # type: ignore[arg-type]
                                 new_side if side == "rhs" else curr.rhs)  # type: ignore[arg-type]
            else:
                cand = ParsedLine("", "expression", expr=new_side)
            if not _equiv(prev, cand, mode, var):
                continue
            written = evaluate(term)
            other = "rhs" if side == "lhs" else "lhs"
            moved = mode == "solve" and any(sp.simplify(written - t) == 0 for t in prev_terms[other]) \
                and not any(sp.simplify(written - t) == 0 for t in prev_terms[side])
            ev_terms = [evaluate(t) for t in terms]
            fixed_terms = [(-t if j == i else t) for j, t in enumerate(ev_terms)]
            blank_terms: list = [(r"\square" if j == i else t) for j, t in enumerate(ev_terms)]
            if mode == "solve":
                other_expr = curr.rhs if side == "lhs" else curr.lhs
                other_tex = render_terms([evaluate(t) for t in add_terms(other_expr)])  # type: ignore[arg-type]
                if side == "lhs":
                    fixed_tex = f"{render_terms(fixed_terms)} = {other_tex}"
                    blank_tex = f"{render_terms(blank_terms)} = {other_tex}"
                else:
                    fixed_tex = f"{other_tex} = {render_terms(fixed_terms)}"
                    blank_tex = f"{other_tex} = {render_terms(blank_terms)}"
            else:
                fixed_tex, blank_tex = render_terms(fixed_terms), render_terms(blank_terms)
            ev = {
                "fixed_tex": fixed_tex,
                "blank_tex": blank_tex,
                "blank_expected": str(-written),
                "term": sp.latex(written),
                "correct_term": sp.latex(-written),
                "side": side,
                "from_side": other,
                "magnitude": sp.latex(abs(written)) if written.is_number else sp.latex(written),
            }
            return ErrorFinding(-1, "transposition_sign" if moved else "sign_slip",
                                "careless", "high", ev)
    return None




def _misconception_rules(prev: ParsedLine, curr: ParsedLine, mode: str, var: sp.Symbol | None) -> list[ErrorFinding]:
    found: list[ErrorFinding] = []
    seen: set[str] = set()
    targets = [("lhs", prev.lhs), ("rhs", prev.rhs)] if mode == "solve" else [("expr", prev.expr)]
    for side, expr in targets:
        if expr is None:
            continue
        for v in expression_variants(expr):
            if mode == "solve":
                cand = _equation(v.new_expr if side == "lhs" else prev.lhs,  # type: ignore[arg-type]
                                 v.new_expr if side == "rhs" else prev.rhs)  # type: ignore[arg-type]
            else:
                cand = ParsedLine("", "expression", expr=v.new_expr)
            if v.rule not in seen and _equiv(cand, curr, mode, var):
                seen.add(v.rule)
                node = expr
                for i in v.path:
                    node = node.args[i]  # type: ignore[assignment]
                fixed_side = evaluate(replace_at(expr, v.path, sp.expand(evaluate(node))))
                if mode == "solve":
                    l_ = fixed_side if side == "lhs" else evaluate(prev.lhs)  # type: ignore[arg-type]
                    r_ = fixed_side if side == "rhs" else evaluate(prev.rhs)  # type: ignore[arg-type]
                    v.evidence["fixed_tex"] = f"{sp.latex(l_)} = {sp.latex(r_)}"
                else:
                    v.evidence["fixed_tex"] = sp.latex(fixed_side)
                found.append(ErrorFinding(-1, v.rule, ERROR_CATEGORY[v.rule], "high", {**v.evidence, "side": side}))
    return found


def _divide_by_variable(prev: ParsedLine, curr: ParsedLine, var: sp.Symbol) -> ErrorFinding | None:
    lhs, rhs = evaluate(prev.lhs), evaluate(prev.rhs)  # type: ignore[arg-type]
    try:
        g = sp.gcd(sp.factor(lhs), sp.factor(rhs))
    except Exception:
        return None
    if not (g.has(var) and sp.degree(g, var) >= 1):
        return None
    cand = _equation(sp.cancel(lhs / g), sp.cancel(rhs / g))
    if not _equiv(cand, curr, "solve", var):
        return None
    lost = sp.solveset(g, var, sp.S.Reals)
    return ErrorFinding(-1, "divide_by_variable", "conceptual", "high", {
        "divisor": sp.latex(g),
        "divisor_expr": str(g),
        "lost": describe_set(lost),
        "lost_value": sp.latex(next(iter(lost))) if isinstance(lost, sp.FiniteSet) and lost else "",
        "zero_form": sp.latex(sp.expand(lhs - rhs)),
        "fixed_tex": f"{sp.latex(sp.factor(sp.expand(lhs - rhs)))} = 0",
        "blank_tex": rf"{sp.latex(sp.expand(lhs - rhs))} = 0 \;\Rightarrow\; {sp.latex(g)}\left(\square\right) = 0",
        "blank_expected": str(sp.cancel(sp.expand(lhs - rhs) / g)),
    })


def _one_side_ev(side: str, op: str, amount: sp.Expr, untouched: sp.Expr, result: sp.Expr,
                 changed: sp.Expr) -> dict[str, str]:
    if side == "lhs":
        fixed, blank = f"{sp.latex(changed)} = {sp.latex(result)}", rf"{sp.latex(changed)} = \square"
    else:
        fixed, blank = f"{sp.latex(result)} = {sp.latex(changed)}", rf"\square = {sp.latex(changed)}"
    return {"side": side, "op": op, "amount": sp.latex(amount), "untouched": sp.latex(untouched),
            "result": sp.latex(result), "fixed_tex": fixed, "blank_tex": blank, "blank_expected": str(result)}


def _one_sided(prev: ParsedLine, curr: ParsedLine, var: sp.Symbol) -> ErrorFinding | None:
    pl, pr = evaluate(prev.lhs), evaluate(prev.rhs)  # type: ignore[arg-type]
    cl, cr = evaluate(curr.lhs), evaluate(curr.rhs)  # type: ignore[arg-type]
    for changed, (p_ch, c_ch, p_same, c_same) in (("lhs", (pl, cl, pr, cr)), ("rhs", (pr, cr, pl, cl))):
        if sp.simplify(p_same - c_same) != 0 or sp.simplify(p_ch - c_ch) == 0:
            continue
        if not p_ch.has(var):
            continue
        ratio = sp.simplify(c_ch / p_ch)
        if ratio.is_number and ratio not in (0, 1):
            op = "multiplied" if abs(ratio) > 1 else "divided"
            amount = abs(ratio) if abs(ratio) > 1 else 1 / abs(ratio)
            result = sp.simplify(p_same * ratio)
            return ErrorFinding(-1, "one_side_only", "conceptual", "high", _one_side_ev(
                changed, op, amount, p_same, result, c_ch))
        delta = sp.simplify(c_ch - p_ch)
        if delta.is_number:
            op = "added" if delta > 0 else "subtracted"
            return ErrorFinding(-1, "one_side_only", "conceptual", "high", _one_side_ev(
                changed, op, abs(delta), p_same, p_same + delta, c_ch))
    return None


def _inverse_operation(prev: ParsedLine, curr: ParsedLine, var: sp.Symbol) -> ErrorFinding | None:
    pl, pr = evaluate(prev.lhs), evaluate(prev.rhs)  # type: ignore[arg-type]
    cl, cr = evaluate(curr.lhs), evaluate(curr.rhs)  # type: ignore[arg-type]
    if pl == 0 or pr == 0:
        return None
    r1, r2 = sp.simplify(cl / pl), sp.simplify(cr / pr)
    if r1.is_number and r2.is_number and r1 not in (0, 1, -1) and sp.simplify(r1 * r2 - 1) == 0:
        # e.g. 2x = 16 -> x = 32 : the left was divided by 2, the right multiplied by 2
        amount = abs(r1) if abs(r1) > 1 else 1 / abs(r1)
        a_tex, l_tex, r_tex = sp.latex(amount), sp.latex(pl), sp.latex(pr)
        if abs(r1) < 1:  # the student divided the left -> correct move: divide both sides
            correct_op, result = "divide", pr / amount
            fixed = rf"\frac{{{l_tex}}}{{{a_tex}}} = \frac{{{r_tex}}}{{{a_tex}}}"
            blank = rf"\frac{{{l_tex}}}{{{a_tex}}} = \frac{{{r_tex}}}{{\square}}"
        else:
            correct_op, result = "multiply", pr * amount
            fixed = rf"{a_tex} \times {sp.latex(pl, order='none')} = {a_tex} \times {r_tex}"
            blank = rf"{a_tex} \times {sp.latex(pl)} = \square \times {r_tex}"
        return ErrorFinding(-1, "inverse_operation", "conceptual", "high", {
            "amount": a_tex, "lhs": l_tex, "rhs": r_tex, "correct_op": correct_op,
            "rhs_result": str(result), "fixed_tex": fixed, "blank_tex": blank, "blank_expected": str(amount),
        })
    return None


def _partial_division(prev: ParsedLine, curr: ParsedLine, var: sp.Symbol) -> ErrorFinding | None:
    """One side divided by k, but on the other side only *some* terms were divided.

    e.g. 2x + 4 = 10 -> x + 4 = 5 : the right side was halved, but only 2x on the left.
    Evidence: dividing exactly that subset of terms by k reproduces the student's line.
    """
    pl, pr = evaluate(prev.lhs), evaluate(prev.rhs)  # type: ignore[arg-type]
    cl, cr = evaluate(curr.lhs), evaluate(curr.rhs)  # type: ignore[arg-type]
    for side, p_part, c_part, p_full, c_full in (("lhs", pl, cl, pr, cr), ("rhs", pr, cr, pl, cl)):
        if p_full == 0:
            continue
        ratio = sp.simplify(c_full / p_full)
        if not (ratio.is_Rational and ratio != 0 and abs(ratio) < 1 and (1 / ratio).is_Integer):
            continue
        k = sp.Integer(1 / ratio)
        terms = list(sp.Add.make_args(sp.expand(p_part)))
        if not 2 <= len(terms) <= 6:
            continue
        for mask in range(1, 2 ** len(terms) - 1):  # non-empty, proper subsets
            divided = [t for i, t in enumerate(terms) if mask >> i & 1]
            kept = [t for i, t in enumerate(terms) if not mask >> i & 1]
            if sp.simplify(sum(t / k for t in divided) + sum(kept) - c_part) != 0:
                continue
            kept_sum = sp.Add(*kept)
            kept_div = sp.simplify(kept_sum / k)
            good_part = sp.expand(p_part / k)
            rest = sp.expand(good_part - kept_div)
            sign, box_val = ("-", -kept_div) if kept_div.could_extract_minus_sign() else ("+", kept_div)
            box = rf"{sp.latex(rest)} {sign} \square" if rest != 0 else r"\square"
            other = sp.latex(sp.expand(c_full))
            if side == "lhs":
                fixed, blank = f"{sp.latex(good_part)} = {other}", f"{box} = {other}"
            else:
                fixed, blank = f"{other} = {sp.latex(good_part)}", f"{other} = {box}"
            return ErrorFinding(-1, "partial_division", "conceptual", "high", {
                "side": side, "k": sp.latex(k), "kept_tex": sp.latex(kept_sum),
                "kept_div": str(kept_div), "fixed_tex": fixed, "blank_tex": blank,
                "blank_expected": str(box_val),
            })
    return None


def _domain_violation(prev: ParsedLine, curr: ParsedLine, var: sp.Symbol) -> ErrorFinding | None:
    """A new 'solution' makes a denominator of the previous line zero."""
    try:
        sp_prev, sp_curr = solution_set(prev, var), solution_set(curr, var)
    except Unverifiable:
        return None
    if not isinstance(sp_curr, sp.FiniteSet):
        return None
    gained = sp_curr - sp_prev
    if not isinstance(gained, sp.FiniteSet) or not gained:
        return None
    dens = [sp.fraction(sp.together(evaluate(s)))[1] for s in (prev.lhs, prev.rhs)]  # type: ignore[arg-type]
    for g in gained:
        for den in dens:
            if den.has(var) and sp.simplify(den.subs(var, g)) == 0:
                return ErrorFinding(-1, "domain_violation", "conceptual", "high", {
                    "value": sp.latex(g), "denominator": sp.latex(den),
                })
    return None


def _cross_multiplication(prev: ParsedLine, curr: ParsedLine, var: sp.Symbol) -> ErrorFinding | None:
    a, b = sp.fraction(evaluate(prev.lhs))  # type: ignore[arg-type]
    c, d = sp.fraction(evaluate(prev.rhs))  # type: ignore[arg-type]
    if b == 1 and d == 1:
        return None
    for wrong in (_equation(a * c, b * d), _equation(a * b, c * d)):
        if _equiv(wrong, curr, "solve", var):
            return ErrorFinding(-1, "cross_multiplication", "conceptual", "high", {
                "a": sp.latex(a), "b": sp.latex(b), "c": sp.latex(c), "d": sp.latex(d),
                "fixed_tex": f"{sp.latex(a * d)} = {sp.latex(b * c)}",
                "blank_tex": rf"{sp.latex(a * d)} = \square", "blank_expected": str(sp.expand(b * c)),
            })
    return None


def _root_change(prev: ParsedLine, curr: ParsedLine, var: sp.Symbol) -> ErrorFinding | None:
    try:
        sp_prev, sp_curr = solution_set(prev, var), solution_set(curr, var)
    except Unverifiable:
        return None
    def as_set(s: sp.Set) -> set | None:
        if s == sp.S.EmptySet:
            return set()
        return set(s) if isinstance(s, sp.FiniteSet) else None

    prev_roots, curr_roots = as_set(sp_prev), as_set(sp_curr)
    if prev_roots is None or curr_roots is None:
        return None
    lost = prev_roots - curr_roots
    gained = curr_roots - prev_roots
    sp_prev, sp_curr = sp.FiniteSet(*prev_roots), sp.FiniteSet(*curr_roots)
    if lost and not gained and sp_curr:
        kept = list(sp_curr)
        if prev.kind == "equation" and len(kept) == 1 and -kept[0] in lost:
            d = sp.Poly(equation_difference(prev), var) if equation_difference(prev).is_polynomial(var) else None
            if d is not None and d.degree() == 2 and d.coeff_monomial(var) == 0:
                return ErrorFinding(-1, "missing_plus_minus", "conceptual", "high", {
                    "kept": sp.latex(kept[0]), "square": sp.latex(kept[0] ** 2),
                    "other": str(-kept[0]),
                    "fixed_tex": rf"{sp.latex(var)} = \pm {sp.latex(abs(kept[0]))}",
                    "blank_tex": rf"{sp.latex(var)} = \pm \square", "blank_expected": str(abs(kept[0])),
                })
        return ErrorFinding(-1, "lost_solution", "reasoning", "medium", {
            "count_prev": str(len(sp_prev)), "count_curr": str(len(sp_curr)),
            "kept": describe_set(sp_curr),
        })
    if gained and not lost:
        return ErrorFinding(-1, "gained_solution", "reasoning", "medium", {
            "extra": describe_set(sp.FiniteSet(*gained)),
        })
    return None


def _numbers(expr: sp.Expr) -> list[tuple[tuple[int, ...], sp.Expr]]:
    out = []
    for path, node in walk(expr):
        if node.is_Number and node not in (-1, 1) and node.is_rational:
            # skip exponents: the parent of an exponent is a Pow and index is 1
            parent_path = path[:-1]
            parent = expr
            for i in parent_path:
                parent = parent.args[i]  # type: ignore[assignment]
            if isinstance(parent, sp.Pow) and path and path[-1] == 1:
                continue
            out.append((path, node))
    return out


def _arithmetic_slip(prev: ParsedLine, curr: ParsedLine, mode: str, var: sp.Symbol | None) -> ErrorFinding | None:
    k = sp.Dummy("k")
    candidates: list[tuple[int, ErrorFinding]] = []
    sides = [("lhs", curr.lhs, prev.lhs), ("rhs", curr.rhs, prev.rhs)] if mode == "solve" \
        else [("expr", curr.expr, prev.expr)]
    try:
        target = solution_set(prev, var) if mode == "solve" else None  # type: ignore[arg-type]
    except Unverifiable:
        return None
    for side, expr, prev_side in sides:
        if expr is None:
            continue
        for path, num in _numbers(expr):
            new_side = replace_at(expr, path, k)
            if mode == "solve":
                if not isinstance(target, sp.FiniteSet) or not target:
                    return None
                cand_l = evaluate(new_side if side == "lhs" else curr.lhs)  # type: ignore[arg-type]
                cand_r = evaluate(new_side if side == "rhs" else curr.rhs)  # type: ignore[arg-type]
                r0 = next(iter(target))
                sols = sp.solve(sp.Eq(cand_l.subs(var, r0), cand_r.subs(var, r0)), k)
            else:
                diff = sp.expand(evaluate(new_side) - evaluate(prev.expr))  # type: ignore[arg-type]
                syms = sorted(diff.free_symbols - {k}, key=str)
                coeffs = sp.Poly(diff, *syms).coeffs() if syms else [diff]
                sols = sp.solve(coeffs, k, dict=False)
                if isinstance(sols, dict):
                    sols = [sols.get(k)] if k in sols else []
            for s0 in sols if isinstance(sols, list) else [sols]:
                if s0 is None or s0 == num or not getattr(s0, "is_rational", False):
                    continue
                fixed = replace_at(expr, path, s0)
                if mode == "solve":
                    cand = _equation(fixed if side == "lhs" else curr.lhs,  # type: ignore[arg-type]
                                     fixed if side == "rhs" else curr.rhs)  # type: ignore[arg-type]
                else:
                    cand = ParsedLine("", "expression", expr=fixed)
                if not _equiv(prev, cand, mode, var):
                    continue
                score = 0
                if s0.is_integer:
                    score += 2
                if prev_side is not None and not expressions_equal(prev_side, expr):
                    score += 2
                if abs(s0 - num) <= 10:
                    score += 1
                box = sp.Symbol(r"\square")
                fixed_side_tex = sp.latex(evaluate(fixed))
                blank_side_tex = sp.latex(evaluate(replace_at(expr, path, box)))
                if mode == "solve":
                    other = sp.latex(evaluate(curr.rhs if side == "lhs" else curr.lhs))  # type: ignore[arg-type]
                    pair = (fixed_side_tex, other) if side == "lhs" else (other, fixed_side_tex)
                    bpair = (blank_side_tex, other) if side == "lhs" else (other, blank_side_tex)
                    fixed_tex, blank_tex = f"{pair[0]} = {pair[1]}", f"{bpair[0]} = {bpair[1]}"
                else:
                    fixed_tex, blank_tex = fixed_side_tex, blank_side_tex
                ev = {"wrong": sp.latex(num), "side": side, "fixed_tex": fixed_tex, "blank_tex": blank_tex,
                      "blank_expected": str(s0)}
                if prev_side is not None and not evaluate(prev_side).free_symbols and \
                        not evaluate(expr).free_symbols and len(add_terms(prev_side)) > 1:
                    ev["compute"] = sp.latex(prev_side, order="none")
                    ev["compute_value"] = sp.latex(evaluate(prev_side))
                candidates.append((score, ErrorFinding(-1, "arithmetic_slip", "careless", "high", ev)))
    if not candidates:
        return None
    candidates.sort(key=lambda c: -c[0])
    best = candidates[0][1]
    if len(candidates) > 1 and candidates[1][0] == candidates[0][0]:
        best.confidence = "medium"
    return best


def _transposition_combined(prev: ParsedLine, curr: ParsedLine, var: sp.Symbol) -> ErrorFinding | None:
    """A term moved across '=' WITHOUT changing sign and was combined in the same step.

    Example: 4x - 8 = 12  ->  4x = 4   (the student computed 12 - 8).
    _sign_flip cannot see this because the moved term is no longer written out, and
    without this check the step was mislabelled as an arithmetic slip ("your method is
    right"). We rebuild the exact wrong move and require it to reproduce the student's
    line. Confidence is "medium": the moved term is not visible, so a calculation slip
    that happens to give the same number cannot be ruled out.
    """
    if prev.kind != "equation" or curr.kind != "equation":
        return None
    pl, pr = evaluate(prev.lhs), evaluate(prev.rhs)  # type: ignore[arg-type]
    terms = {"lhs": [evaluate(t) for t in add_terms(prev.lhs)],  # type: ignore[arg-type]
             "rhs": [evaluate(t) for t in add_terms(prev.rhs)]}  # type: ignore[arg-type]
    for from_side, to_side in (("lhs", "rhs"), ("rhs", "lhs")):
        if len(terms[from_side]) < 2:
            continue  # moving the only term would leave 0 on that side
        stay_total, dest_total = (pl, pr) if from_side == "lhs" else (pr, pl)
        for t in terms[from_side]:
            if t == 0:
                continue
            stay, kept_sign = stay_total - t, dest_total + t  # the wrong move
            wrong = _equation(stay, kept_sign) if from_side == "lhs" else _equation(kept_sign, stay)
            if not _equiv(wrong, curr, "solve", var):
                continue
            correct = dest_total - t
            dest_terms = render_terms([*terms[to_side], r"\square"])
            if from_side == "lhs":
                fixed_tex, blank_tex = f"{sp.latex(stay)} = {sp.latex(correct)}", f"{sp.latex(stay)} = {dest_terms}"
            else:
                fixed_tex, blank_tex = f"{sp.latex(correct)} = {sp.latex(stay)}", f"{dest_terms} = {sp.latex(stay)}"
            return ErrorFinding(-1, "transposition_sign", "careless", "medium", {
                "term": sp.latex(t), "correct_term": sp.latex(-t), "side": to_side, "from_side": from_side,
                "magnitude": sp.latex(abs(t)) if t.is_number else sp.latex(t), "combined": "1",
                "fixed_tex": fixed_tex, "blank_tex": blank_tex, "blank_expected": str(-t),
            }, alternatives=["arithmetic_slip"])
    return None


def classify_step(prev: ParsedLine, curr: ParsedLine, mode: str, var: sp.Symbol | None) -> ErrorFinding:
    """Explain *why* prev -> curr is invalid. Always returns a finding."""
    findings: list[ErrorFinding] = _misconception_rules(prev, curr, mode, var)
    if not findings:
        f = _sign_flip(prev, curr, mode, var)
        if f:
            findings.append(f)
            # 3x + 6 = 12 -> 3x + 2 = 4 also fits "divided only some terms":
            # record it so the ambiguity lowers confidence instead of hiding.
            if mode == "solve" and var is not None and prev.kind == "equation" and curr.kind == "equation":
                alt = _partial_division(prev, curr, var)
                if alt:
                    findings.append(alt)
    if not findings and mode == "solve" and var is not None:
        f = _transposition_combined(prev, curr, var)
        if f:
            findings.append(f)
    if not findings and mode == "solve" and var is not None and prev.kind == "equation":
        checks = [_domain_violation, _cross_multiplication, _divide_by_variable]
        if curr.kind == "equation":
            checks += [_inverse_operation, _one_sided, _partial_division]
        for check in checks:
            f = check(prev, curr, var)
            if f:
                findings.append(f)
                break
    if not findings:
        f = _arithmetic_slip(prev, curr, mode, var) if curr.kind != "roots" else None
        if f:
            findings.append(f)
    if not findings and mode == "solve" and var is not None:
        f = _root_change(prev, curr, var)
        if f:
            findings.append(f)
    if not findings:
        return ErrorFinding(-1, "invalid_step", "unclear", "medium", {})
    best = findings[0]
    best.alternatives = best.alternatives + [f.type for f in findings[1:] if f.type not in best.alternatives]
    if best.alternatives:
        best.confidence = "medium"
    return best


# ---------------------------------------------------------------------------
# full diagnosis


def _detect_mode_and_var(question: ParsedLine | None, lines: list[ParsedLine], task: str) -> tuple[str, sp.Symbol | None]:
    pool = [question] if question is not None else []
    pool += lines
    if task in ("simplify", "evaluate", "expand", "factorise"):
        mode = "simplify"
    elif task == "solve":
        mode = "solve"
    else:
        mode = "solve" if any(p.kind in ("equation", "roots") for p in pool) else "simplify"
    syms: set[sp.Symbol] = set()
    for p in pool:
        syms |= p.symbols()
    var = sorted(syms, key=str)[0] if len(syms) == 1 else None
    if mode == "solve" and var is None and question is not None and question.kind == "equation":
        qs = question.symbols()
        var = sorted(qs, key=str)[0] if len(qs) == 1 else None
    return mode, var


def diagnose(question_text: str, task: str, inputs: list[LineInput]) -> Diagnosis:
    warnings: list[str] = []
    steps: list[StepResult] = []

    try:
        question = parse_line(question_text) if question_text.strip() else None
    except ParseError as exc:
        return Diagnosis("solve", None, [], None, [], "unsupported", "", [],
                         f"I could not read the question as maths ({exc}). Please check it.")

    parsed: list[tuple[int, LineInput, ParsedLine | None, str]] = []
    for i, li in enumerate(inputs, start=1):
        if li.crossed_out:
            parsed.append((i, li, None, "crossed out"))
            continue
        try:
            parsed.append((i, li, parse_line(li.text), ""))
        except ParseError as exc:
            parsed.append((i, li, None, str(exc)))

    readable = [p for _, _, p, _ in parsed if p is not None]
    mode, var = _detect_mode_and_var(question, readable, task)

    if mode == "solve" and var is None:
        return Diagnosis(mode, None, [], None, [], "unsupported", "", [],
                         "This looks like an equation with more than one unknown (for example a pair of "
                         "linear equations). This prototype checks equations in one unknown and "
                         "expressions. Please try a one-variable question.")
    if mode == "simplify" and question is not None and question.kind == "equation":
        mode = "solve"

    # In simplify mode a question written as "Simplify (x+3)^2" is an expression.
    if question is not None and mode == "simplify" and question.expr is None:
        question = None

    true_answer = ""
    if question is not None:
        try:
            if mode == "solve":
                true_answer = describe_set(solution_set(question, var))  # type: ignore[arg-type]
            else:
                true_answer = sp.latex(sp.simplify(evaluate(question.expr)))  # type: ignore[arg-type]
        except Unverifiable as exc:
            return Diagnosis(mode, str(var), [], None, [], "unsupported", "", [], f"Unsupported question: {exc}.")
        steps.append(StepResult(0, question_text, "given", "question"))

    prev: ParsedLine | None = question
    prev_index = 0
    first_error: ErrorFinding | None = None
    other_errors: list[int] = []
    chain_broken = False

    for idx, li, line, problem in parsed:
        conf = max(0.0, min(1.0, li.confidence))
        if line is None:
            status = "skipped" if li.crossed_out else "unreadable"
            steps.append(StepResult(idx, li.text, status, "", conf, note=problem))
            if status == "unreadable":
                warnings.append(f"Line {idx} could not be read ({problem}). Please correct it.")
            continue
        if conf < 0.6:
            warnings.append(f"Line {idx} was hard to read (confidence {conf:.0%}). Please confirm it.")
        if mode == "simplify" and line.kind != "expression":
            steps.append(StepResult(idx, li.text, "unverified", "", conf, note="expected an expression"))
            continue
        sol_text = ""
        if mode == "solve":
            try:
                sol_text = describe_set(solution_set(line, var))  # type: ignore[arg-type]
            except Unverifiable as exc:
                steps.append(StepResult(idx, li.text, "unverified", "", conf, note=str(exc)))
                continue
        if prev is None:
            steps.append(StepResult(idx, li.text, "given", "first line", conf, sol_text))
            prev, prev_index = line, idx
            continue
        try:
            ok = lines_equivalent(prev, line, mode, var)
        except Unverifiable as exc:
            steps.append(StepResult(idx, li.text, "unverified", "", conf, sol_text, str(exc)))
            continue
        except Exception:  # never crash a lesson on an unexpected SymPy edge case
            steps.append(StepResult(idx, li.text, "unverified", "", conf, sol_text,
                                    "I could not check this step"))
            continue
        if ok:
            rule = describe_valid_step(prev, line, mode, var)
            status = "carried_forward" if chain_broken else "valid"
            steps.append(StepResult(idx, li.text, status, rule, conf, sol_text))
        else:
            try:
                finding = classify_step(prev, line, mode, var)
            except Exception:
                finding = ErrorFinding(-1, "invalid_step", "unclear", "medium", {})
            finding.line = idx
            finding.evidence["prev_line"] = str(prev_index)
            if conf < 0.75:
                finding.confidence = "low"
                warnings.append(f"The mistake I found is on line {idx}, which was hard to read. "
                                "If I misread it, please fix the line first.")
            if first_error is None:
                first_error = finding
                chain_broken = True
                steps.append(StepResult(idx, li.text, "first_error", finding.type, conf, sol_text))
            else:
                other_errors.append(idx)
                steps.append(StepResult(idx, li.text, "independent_error", finding.type, conf, sol_text))
        prev, prev_index = line, idx

    # final status --------------------------------------------------------------
    final_status = "unverified"
    last = next((p for _, _, p, _ in reversed(parsed) if p is not None), None)
    if last is not None and question is not None:
        try:
            if mode == "solve":
                same = sets_equal(solution_set(last, var), solution_set(question, var))  # type: ignore[arg-type]
                if first_error is None and same and is_solved_form(last, var):
                    final_status = "correct"
                elif first_error is None and same:
                    final_status = "incomplete"
                elif first_error is not None and same and is_solved_form(last, var):
                    # e.g. two mistakes that cancel out: the answer is right, the reasoning is not
                    final_status = "right_answer_wrong_working"
                else:
                    final_status = "wrong"
            else:
                same = expressions_equal(last.expr, question.expr)  # type: ignore[arg-type]
                if same and first_error is None:
                    final_status = "correct"
                elif same:
                    final_status = "right_answer_wrong_working"
                else:
                    final_status = "wrong"
        except (Unverifiable, Exception):
            final_status = "unverified"

    return Diagnosis(mode, str(var) if var is not None else None, steps, first_error, other_errors,
                     final_status, true_answer, warnings)


def check_replacement(prev_text: str, attempt_text: str, mode: str, var_name: str | None) -> tuple[bool, ErrorFinding | None, str]:
    """Check a student's rewritten line against the last *valid* line.

    Returns (is_valid, finding_if_invalid, message_if_unreadable).
    """
    var = sp.Symbol(var_name, real=True) if var_name else None
    try:
        prev = parse_line(prev_text)
        attempt = parse_line(attempt_text)
    except ParseError as exc:
        return False, None, str(exc)
    try:
        if lines_equivalent(prev, attempt, mode, var):
            return True, None, ""
    except Unverifiable as exc:
        return False, None, str(exc)
    finding = classify_step(prev, attempt, mode, var)
    return False, finding, ""


def is_final(text: str, mode: str, var_name: str | None) -> bool:
    var = sp.Symbol(var_name, real=True) if var_name else None
    try:
        line = parse_line(text)
    except ParseError:
        return False
    if mode == "solve":
        return is_solved_form(line, var)
    return line.expr is not None and evaluate(line.expr).is_number is True or \
        (line.expr is not None and sp.simplify(evaluate(line.expr)) == evaluate(line.expr))


