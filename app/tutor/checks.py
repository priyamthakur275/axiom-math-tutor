"""Understanding checks.

After a student repairs their step, we give one *fresh* question that targets
the same idea. Each check knows its correct answer **and** the "trap" answer
that the same misconception would produce — so if the student falls into the
same trap again, the tutor can say exactly that, instead of just "wrong".

Two difficulties:
  * near     - same shape as the original problem (for students who struggled)
  * transfer - a small twist (for students who fixed it quickly)

Numbers come from a seeded RNG so demo sessions are reproducible.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from typing import Any

import sympy as sp

from ..math_engine.parsing import ParseError, evaluate, parse_answer, parse_line
from .hints import tr

y = sp.Symbol("y", real=True)


@dataclass
class Check:
    prompt: str
    mode: str  # solve | simplify | choice
    expected: str  # SymPy text (set given as "[a, b]")
    trap: str | None = None
    trap_note: str = ""
    form: str = ""  # "expanded" | "number" | ""
    problem: str = ""  # plain-text version of the question (used by tests to verify the answer)
    options: list[str] = field(default_factory=list)
    correct_option: int = -1

    def public(self) -> dict[str, Any]:
        return {"prompt": self.prompt, "kind": "choice" if self.mode == "choice" else "math",
                "options": self.options}


def _lin(rng: random.Random) -> tuple[int, int, int]:
    """a*y - b = c with a whole-number answer (c > 0)."""
    while True:
        a, ans, b = rng.randint(2, 6), rng.randint(2, 9), rng.randint(3, 9)
        c = a * ans - b
        if c > 0:
            return a, b, c


def make_check(error_type: str, difficulty: str, lang: str, seed: int) -> Check:
    check = _make_check(error_type, difficulty, lang, seed)
    check.problem = _plain(_make_check(error_type, difficulty, "en", seed).prompt)
    return check


def _plain(prompt: str) -> str:
    """'Solve for $y$: $5y - 4 = 36$' -> '5y - 4 = 36' (the last $...$ block, LaTeX -> text)."""
    blocks = re.findall(r"\$([^$]+)\$", prompt)
    tex = blocks[-1] if blocks else ""
    tex = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", tex)
    tex = tex.replace("\\cdot", "*").replace("{", "(").replace("}", ")")
    return tex


def _make_check(error_type: str, difficulty: str, lang: str, seed: int) -> Check:
    rng = random.Random(seed)
    L = lang

    if error_type in ("transposition_sign", "sign_slip", "arithmetic_slip", "invalid_step", "gained_solution"):
        if difficulty == "transfer":
            a, c = rng.randint(4, 7), rng.randint(1, 3)
            ans, b = rng.randint(2, 6), rng.randint(2, 9)
            d = (a - c) * ans + b  # a y + b = c y + d  ->  y = ans
            cy = "y" if c == 1 else f"{c}y"
            q = f"{a}y + {b} = {cy} + {d}" if d >= 0 else f"{a}y + {b} = {cy} - {-d}"
            wrong = sp.Rational(d + b, a - c)  # +b moved across without changing sign
            return Check(tr(L, f"Solve for $y$: ${q}$", f"$y$ ज्ञात कीजिए: ${q}$"), "solve", str(ans),
                         str(wrong) if wrong != ans else None,
                         tr(L, "That's the answer you get if a term keeps its sign when it crosses '='.",
                            "यह वही उत्तर है जो तब आता है जब कोई पद '=' पार करते समय अपना चिह्न नहीं बदलता।"))
        a, b, c = _lin(rng)
        ans = sp.Rational(c + b, a)
        wrong = sp.Rational(c - b, a)
        return Check(tr(L, f"Solve for $y$: ${a}y - {b} = {c}$", f"$y$ ज्ञात कीजिए: ${a}y - {b} = {c}$"),
                     "solve", str(ans), str(wrong) if wrong != ans else None,
                     tr(L, f"Careful — that's what you get if $-{b}$ stays $-{b}$ after crossing '='.",
                        f"ध्यान दीजिए — यह तब आता है जब '=' पार करने के बाद भी $-{b}$, $-{b}$ ही रहता है।"))

    if error_type == "negative_distribution":
        m, n = rng.randint(6, 12), rng.randint(2, 5)
        if difficulty == "transfer":
            return Check(tr(L, f"Simplify: $3y - (y - {n}) + {m}$", f"सरल कीजिए: $3y - (y - {n}) + {m}$"),
                         "simplify", f"2*y + {m + n}", f"2*y + {m - n}",
                         tr(L, "The minus in front of the bracket has to reach the last term too.",
                            "कोष्ठक के आगे का ऋण चिह्न आख़िरी पद तक भी पहुँचना चाहिए।"), "expanded")
        return Check(tr(L, f"Simplify: ${m} - (y - {n})$", f"सरल कीजिए: ${m} - (y - {n})$"),
                     "simplify", f"{m + n} - y", f"{m - n} - y",
                     tr(L, f"The minus sign must also multiply $-{n}$: $-(-{n}) = +{n}$.",
                        f"ऋण चिह्न को $-{n}$ से भी गुणा करना है: $-(-{n}) = +{n}$।"), "expanded")

    if error_type == "distribution_first_term_only":
        k, n = rng.randint(3, 7), rng.randint(2, 9)
        if difficulty == "transfer":
            return Check(tr(L, f"Expand: ${k}(2y - {n})$", f"विस्तार कीजिए: ${k}(2y - {n})$"), "simplify",
                         f"{2 * k}*y - {k * n}", f"{2 * k}*y - {n}",
                         tr(L, f"The ${k}$ has to multiply the $-{n}$ as well.", f"${k}$ को $-{n}$ से भी गुणा करना है।"),
                         "expanded")
        return Check(tr(L, f"Expand: ${k}(y + {n})$", f"विस्तार कीजिए: ${k}(y + {n})$"), "simplify",
                     f"{k}*y + {k * n}", f"{k}*y + {n}",
                     tr(L, f"The ${k}$ has to multiply the ${n}$ as well.", f"${k}$ को ${n}$ से भी गुणा करना है।"),
                     "expanded")

    if error_type == "square_of_sum":
        n = rng.randint(2, 7)
        if difficulty == "transfer":
            return Check(tr(L, f"Expand: $(y - {n})^2$", f"विस्तार कीजिए: $(y - {n})^2$"), "simplify",
                         f"y^2 - {2 * n}*y + {n * n}", f"y^2 + {n * n}",
                         tr(L, "The two middle rectangles are missing again.", "बीच के दो आयत फिर छूट गए।"), "expanded")
        return Check(tr(L, f"Expand: $(y + {n})^2$", f"विस्तार कीजिए: $(y + {n})^2$"), "simplify",
                     f"y^2 + {2 * n}*y + {n * n}", f"y^2 + {n * n}",
                     tr(L, "The two middle rectangles are missing again.", "बीच के दो आयत फिर छूट गए।"), "expanded")

    if error_type == "fraction_addition":
        b, d = rng.choice([(3, 6), (2, 6), (4, 8), (3, 9), (2, 5), (3, 4)])
        top = 2 if difficulty == "transfer" else 1
        expr = sp.Rational(top, b) + sp.Rational(1, d)
        return Check(tr(L, f"Work out: $\\frac{{{top}}}{{{b}}} + \\frac{{1}}{{{d}}}$",
                        f"हल कीजिए: $\\frac{{{top}}}{{{b}}} + \\frac{{1}}{{{d}}}$"), "simplify", str(expr),
                     str(sp.Rational(top + 1, b + d)),
                     tr(L, "That's tops-plus-tops over bottoms-plus-bottoms again — find a common denominator first.",
                        "यह फिर अंश+अंश / हर+हर हो गया — पहले समान हर बनाइए।"), "number")

    if error_type in ("exponent_product", "power_of_power"):
        m, n = rng.randint(3, 5), rng.randint(2, 4)  # m >= 3 so that m + n != m * n (2+2 = 2*2)
        if error_type == "exponent_product":
            return Check(tr(L, f"Simplify: $y^{{{m}}} \\cdot y^{{{n}}}$", f"सरल कीजिए: $y^{{{m}}} \\cdot y^{{{n}}}$"),
                         "simplify", f"y^{m + n}", f"y^{m * n}",
                         tr(L, "When multiplying powers of the same base, add the exponents.",
                            "समान आधार की घातों का गुणा करते समय घातांक जोड़ते हैं।"))
        return Check(tr(L, f"Simplify: $(y^{{{m}}})^{{{n}}}$", f"सरल कीजिए: $(y^{{{m}}})^{{{n}}}$"),
                     "simplify", f"y^{m * n}", f"y^{m + n}",
                     tr(L, "A power of a power multiplies the exponents.", "घात की घात में घातांक गुणा होते हैं।"))

    if error_type in ("one_side_only", "inverse_operation"):
        a, ans = rng.randint(3, 7), rng.randint(2, 9)
        if difficulty == "transfer" or error_type == "one_side_only":
            return Check(tr(L, f"Solve for $y$: $\\frac{{y}}{{{a}}} = {ans}$", f"$y$ ज्ञात कीजिए: $\\frac{{y}}{{{a}}} = {ans}$"),
                         "solve", str(a * ans), str(sp.Rational(ans, a)),
                         tr(L, "Both sides need the same operation: multiply both by the denominator.",
                            "दोनों पक्षों पर एक ही क्रिया चाहिए: दोनों को हर से गुणा कीजिए।"))
        return Check(tr(L, f"Solve for $y$: ${a}y = {a * ans}$", f"$y$ ज्ञात कीजिए: ${a}y = {a * ans}$"), "solve",
                     str(ans), str(a * a * ans),
                     tr(L, f"Divide **both** sides by ${a}$ — don't multiply one of them.",
                        f"**दोनों** पक्षों को ${a}$ से भाग दीजिए — किसी एक को गुणा मत कीजिए।"))

    if error_type == "partial_division":
        a, b = rng.randint(2, 5), rng.randint(1, 4)
        ans = b + rng.randint(1, 6)
        if difficulty == "transfer":  # a y - a b = a c  ->  y = c + b
            q, expected, trap = f"{a}y - {a * b} = {a * ans}", ans + b, ans + a * b
        else:  # a y + a b = a c  ->  y = c - b
            q, expected, trap = f"{a}y + {a * b} = {a * ans}", ans - b, ans - a * b
        return Check(tr(L, f"Solve for $y$: ${q}$", f"$y$ ज्ञात कीजिए: ${q}$"), "solve", str(expected), str(trap),
                     tr(L, f"Divide **every** term by ${a}$, including ${a * b}$.",
                        f"**हर** पद को ${a}$ से भाग दीजिए, ${a * b}$ को भी।"))

    if error_type == "cross_multiplication":
        a, b = rng.choice([(3, 2), (4, 3), (6, 4), (5, 2)])
        c = b * rng.randint(2, 4)
        ans = sp.Rational(a * b, c)
        return Check(tr(L, f"Solve for $y$: $\\frac{{y}}{{{a}}} = \\frac{{{b}}}{{{c}}}$",
                        f"$y$ ज्ञात कीजिए: $\\frac{{y}}{{{a}}} = \\frac{{{b}}}{{{c}}}$"), "solve", str(ans),
                     str(sp.Rational(a * c, b)),
                     tr(L, "Each numerator multiplies the *other side's* denominator.",
                        "हर अंश *दूसरी ओर के* हर से गुणा होता है।"))

    if error_type == "divide_by_variable":
        n = rng.choice([2, 4, 6, 7, 8, 9])  # 3 is used in the hint's worked example
        q = f"y^2 = {n}y" if difficulty == "near" else f"2y^2 = {2 * n}y"
        return Check(tr(L, f"Solve for $y$: ${q}$ (give **all** solutions)", f"$y$ ज्ञात कीजिए: ${q}$ (**सभी** हल दीजिए)"),
                     "solve", f"[0, {n}]", f"[{n}]",
                     tr(L, "You lost $y = 0$ again — that happens when you divide by $y$. Factorise instead.",
                        "$y = 0$ फिर छूट गया — यह $y$ से भाग देने पर होता है। उसकी जगह गुणनखंड कीजिए।"))

    if error_type == "missing_plus_minus":
        n = rng.choice([5, 6, 7, 8, 9])  # 3 and 4 are used in the hint's examples
        q = f"y^2 = {n * n}" if difficulty == "near" else f"y^2 - {n * n} = 0"
        return Check(tr(L, f"Solve for $y$: ${q}$ (give **all** solutions)", f"$y$ ज्ञात कीजिए: ${q}$ (**सभी** हल दीजिए)"),
                     "solve", f"[{n}, {-n}]", f"[{n}]",
                     tr(L, f"Remember the negative root: $(-{n})^2 = {n * n}$ too.",
                        f"ऋणात्मक मूल याद रखिए: $(-{n})^2 = {n * n}$ भी है।"))

    if error_type == "lost_solution":
        r1, r2 = rng.randint(1, 5), rng.randint(6, 9)
        return Check(tr(L, f"Solve: $(y - {r1})(y - {r2}) = 0$ (give **all** solutions)",
                        f"हल कीजिए: $(y - {r1})(y - {r2}) = 0$ (**सभी** हल दीजिए)"), "solve",
                     f"[{r1}, {r2}]", f"[{r1}]",
                     tr(L, "Each bracket can be zero — check both.", "हर कोष्ठक शून्य हो सकता है — दोनों जाँचिए।"))

    if error_type == "domain_violation":
        n = rng.randint(2, 6)
        return Check(tr(L, f"Is $y = {n}$ a valid solution of $\\frac{{y}}{{y - {n}}} = \\frac{{{n}}}{{y - {n}}}$?",
                        f"क्या $y = {n}$, $\\frac{{y}}{{y - {n}}} = \\frac{{{n}}}{{y - {n}}}$ का मान्य हल है?"),
                     "choice", "", options=[tr(L, "Yes", "हाँ"), tr(L, "No — it makes a denominator zero", "नहीं — यह हर को शून्य बनाता है")],
                     correct_option=1)

    return _make_check("transposition_sign", difficulty, lang, seed)


def grade(check: Check, answer: str | None, option: int | None) -> tuple[str, str]:
    """Return (verdict, detail). verdict: correct | trap | wrong | unreadable | form."""
    if check.mode == "choice":
        if option is None:
            return "unreadable", ""
        return ("correct" if option == check.correct_option else "wrong"), ""
    if not answer or not answer.strip():
        return "unreadable", "empty"
    try:
        if check.mode == "solve":
            got = parse_answer(answer)
            got_set = set(got) if isinstance(got, list) else {got}
            exp = sp.sympify(check.expected)
            exp_set = set(exp) if isinstance(exp, (list, tuple)) else {exp}
            if got_set == exp_set:
                return "correct", ""
            if check.trap is not None:
                trap = sp.sympify(check.trap)
                trap_set = set(trap) if isinstance(trap, (list, tuple)) else {trap}
                if got_set == trap_set:
                    return "trap", check.trap_note
            return "wrong", ""
        line = parse_line(answer)
        expr = line.expr if line.expr is not None else (line.rhs if line.rhs is not None else None)
        if expr is None:
            return "unreadable", ""
        value = evaluate(expr)
        expected = parse_line(check.expected).expr
        assert expected is not None
        if sp.simplify(value - evaluate(expected)) == 0:
            if check.form == "expanded" and sp.expand(value) != value:
                return "form", "expanded"
            if check.form == "number" and not value.is_number:
                return "form", "number"
            return "correct", ""
        if check.trap is not None:
            trap_expr = parse_line(check.trap).expr
            if trap_expr is not None and sp.simplify(value - evaluate(trap_expr)) == 0:
                return "trap", check.trap_note
        return "wrong", ""
    except (ParseError, sp.SympifyError, TypeError, ValueError):
        return "unreadable", ""
