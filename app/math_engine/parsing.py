"""Turn a line of student mathematics (plain text) into SymPy objects.

Design notes
------------
* We parse with ``evaluate=False`` so that the *structure the student wrote*
  survives (e.g. ``3(x+2)`` stays a product, it is not silently expanded).
  The misconception detectors need that structure.
* Every letter is mapped to a real-valued Symbol, so ``I`` or ``E`` are never
  mistaken for SymPy's imaginary unit or Euler's number.
* Decimals are turned into exact rationals, so ``0.5`` and ``1/2`` compare
  exactly and no floating point error can sneak into a correctness check.
"""

from __future__ import annotations

import re
import string
from dataclasses import dataclass, field

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    rationalize,
    standard_transformations,
)

TRANSFORMS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
    rationalize,
)

LOCAL_SYMBOLS: dict[str, object] = {
    ch: sp.Symbol(ch, real=True) for ch in string.ascii_letters
}
LOCAL_SYMBOLS["sqrt"] = sp.sqrt
LOCAL_SYMBOLS["pi"] = sp.pi

# The only names the parser's generated code may reference.
_SYMPY_GLOBALS: dict[str, object] = {
    name: getattr(sp, name)
    for name in ("Integer", "Float", "Rational", "Symbol", "Add", "Mul", "Pow", "Number")
}

_UNICODE = {
    "−": "-",  # minus sign
    "–": "-",  # en dash
    "—": "-",
    "×": "*",  # multiplication sign
    "⋅": "*",
    "·": "*",
    "÷": "/",
    "²": "^2",
    "³": "^3",
    "√": "sqrt",
    " ": " ",
    " ": " ",
}

# Item labels are single letters a-w only: x, y and z are variables, so
# "(x) + 3 = 7" must keep its "(x)".
_LEADING_NOISE = re.compile(
    r"^\s*(?:=>|⇒|→|∴|\b(?:therefore|hence|so)\b"
    r"|step\s*\d+\s*[:.)]"
    r"|\b(?:sol(?:ution)?|ans(?:wer)?)\s*(?::-|[:.])\s*"
    r"|\b(?:solve|simplify|evaluate|factori[sz]e)\s*(?::-|:)\s*"
    r"|\bq\s*\d*\s*(?::-|[:.)])(?=\s)\s*"
    r"|\((?:i{1,3}|iv|[a-w])\)(?=\s)|[a-w][.)](?=\s)|\d+[.)](?=\s))\s*",
    re.IGNORECASE,
)

_MIXED_FRACTION = re.compile(
    r"(?<![A-Za-z0-9_.)/])(\d+)\s+(?:\((\d+)\)|(\d+))\s*/\s*(?:\((\d+)\)|(\d+))(?![A-Za-z0-9_(.^/])"
)


def _expand_mixed_fraction(match: re.Match[str]) -> str:
    whole = match.group(1)
    num = match.group(2) or match.group(3)
    den = match.group(4) or match.group(5)
    if int(den) == 0:
        return match.group(0)
    return f"({whole} + {num}/{den})"


class ParseError(ValueError):
    """Raised when a line cannot be read as mathematics."""


@dataclass
class ParsedLine:
    """One line of student work after parsing.

    kind:
      * ``equation``  -> ``lhs = rhs``
      * ``roots``     -> ``x = 2 or x = 3`` / ``x = ±3`` (a set of answers)
      * ``expression``-> a bare expression or a ``= ...`` continuation line
    """

    raw: str
    kind: str
    lhs: sp.Expr | None = None
    rhs: sp.Expr | None = None
    expr: sp.Expr | None = None
    variable: sp.Symbol | None = None
    roots: list[sp.Expr] = field(default_factory=list)

    def symbols(self) -> set[sp.Symbol]:
        found: set[sp.Symbol] = set()
        for part in (self.lhs, self.rhs, self.expr):
            if part is not None:
                found |= {s for s in part.free_symbols if isinstance(s, sp.Symbol)}
        if self.variable is not None:
            found.add(self.variable)
        return found


def normalise(text: str) -> str:
    """Clean OCR/handwriting artefacts into the syntax our parser expects."""
    out = text.strip()
    for bad, good in _UNICODE.items():
        out = out.replace(bad, good)
    # remove leading "=>", "therefore", "Step 2:" and friends (repeat: "∴ =>")
    for _ in range(3):
        out = _LEADING_NOISE.sub("", out)
    out = out.rstrip(" .;")
    out = out.replace("**", "^")
    out = re.sub(r"\s+", " ", out)
    # Mixed numbers written with whitespace ("2 6/11" or "2 (6)/(11)") mean
    # "2 + 6/11", never implicit multiplication 2 * 6/11. Run before "-("
    # rewriting so "-2 6/11" becomes "-1*(2 + 6/11)" = -28/11.
    out = _MIXED_FRACTION.sub(_expand_mixed_fraction, out)
    # "-(" -> "-1*(" so that a minus in front of a bracket stays a product
    # instead of being distributed by the parser (we need to *see* it).
    out = re.sub(r"-\s*\(", "-1*(", out)
    return out.strip()


# --- safety -----------------------------------------------------------------
# SymPy's parse_expr() uses Python eval() internally, so it must NEVER see
# arbitrary text. Before parsing we (1) allow only a small character set and
# (2) rewrite every run of letters other than sqrt/pi into single letters
# joined by '*'. After that, the only names eval can see are one-letter
# Symbols (from LOCAL_SYMBOLS), sqrt and pi — no builtins, no attributes,
# no strings, no underscores.

MAX_CHARS = 120
MAX_INTEGER = 10**9
MAX_EXPONENT = 30
MAX_NODES = 150

_ALLOWED = re.compile(r"^[0-9A-Za-z+\-*/^().=, ]*$")
_AMBIGUOUS_DIV = re.compile(r"/\s*\d+(?:\.\d+)?\s*[A-Za-z(]")


def _safe_text(cleaned: str, original: str) -> str:
    if len(cleaned) > MAX_CHARS:
        raise ParseError("this line is too long — write one step per line")
    if re.search(r"[<>≤≥]", cleaned):
        raise ParseError("inequalities are not supported yet")
    if "?" in cleaned:
        raise ParseError("contains an unreadable symbol '?'")
    if not _ALLOWED.match(cleaned) or "==" in cleaned or "//" in cleaned:
        raise ParseError(f"'{original}' contains symbols I can't read as maths")
    if re.search(r"\.(?!\d)|(?<!\d)\.", cleaned):
        raise ParseError("a '.' must be part of a decimal number like 0.5")
    if _AMBIGUOUS_DIV.search(cleaned):
        raise ParseError("this division is ambiguous — write (1/2)x or 1/(2x) with brackets")

    def split_letters(m: re.Match[str]) -> str:
        word = m.group(0)
        if word in ("sqrt", "pi"):
            return word
        return "*".join(word)

    return re.sub(r"[A-Za-z]+", split_letters, cleaned)


def _check_size(expr: sp.Expr) -> None:
    """Reject inputs that could make SymPy hang (power towers, huge numbers)."""
    count = 0
    for node in sp.preorder_traversal(expr):
        count += 1
        if count > MAX_NODES:
            raise ParseError("this line is too complicated for me to check")
        if isinstance(node, sp.Integer) and abs(int(node)) > MAX_INTEGER:
            raise ParseError("a number in this line is too large")
        if isinstance(node, sp.Pow):
            exp = node.exp
            if exp.free_symbols:
                raise ParseError("variables in exponents are not supported")
            if any(isinstance(n, sp.Pow) for n in sp.preorder_traversal(exp)) and exp != sp.Rational(1, 2):
                raise ParseError("powers of powers like 2^3^2 are not supported — use brackets")
            if exp.is_number and abs(exp) > MAX_EXPONENT:
                raise ParseError(f"exponents above {MAX_EXPONENT} are not supported")


def parse_expression(text: str) -> sp.Expr:
    """Parse an expression. Raises ParseError with a readable message."""
    cleaned = normalise(text)
    if not cleaned:
        raise ParseError("empty line")
    safe = _safe_text(cleaned, text)
    try:
        expr = parse_expr(
            safe,
            local_dict=dict(LOCAL_SYMBOLS),
            global_dict={"__builtins__": {}, **_SYMPY_GLOBALS},
            transformations=TRANSFORMS,
            evaluate=False,
        )
    except Exception as exc:  # SymPy raises many exception types
        raise ParseError(f"could not read '{text}' as maths") from exc
    if not isinstance(expr, sp.Expr):
        raise ParseError(f"'{text}' is not an algebraic expression")
    _check_size(expr)
    return expr


def evaluate(expr: sp.Expr) -> sp.Expr:
    """Rebuild an unevaluated tree with normal SymPy evaluation switched on."""
    if not expr.args:
        return expr
    return expr.func(*[evaluate(a) for a in expr.args])


def _split_alternatives(text: str) -> list[str]:
    parts = re.split(r"\s+or\s+|\s+and\s+|,|;|\s+या\s+", text, flags=re.IGNORECASE)
    return [p.strip() for p in parts if p.strip()]


def _solve_piece(piece: str) -> tuple[sp.Symbol, list[sp.Expr]] | None:
    left, right = piece.split("=")
    eq = evaluate(parse_expression(left)) - evaluate(parse_expression(right))
    syms = list(eq.free_symbols)
    if len(syms) != 1:
        return None
    sol = sp.solveset(eq, syms[0], sp.S.Reals)
    if not isinstance(sol, sp.FiniteSet):
        return None
    return syms[0], list(sol)  # type: ignore[return-value]


def _parse_roots(text: str) -> ParsedLine | None:
    """Recognise answer lines such as 'x = 2 or x = 3', 'x = 2, 3', 'x = ±3'."""
    cleaned = normalise(text)
    pm = re.fullmatch(r"([A-Za-z])\s*=\s*(?:±|\+-|\+/-)\s*(.+)", cleaned)
    if pm:
        pm_var = LOCAL_SYMBOLS[pm.group(1)]
        val = evaluate(parse_expression(pm.group(2)))
        return ParsedLine(text, "roots", variable=pm_var, roots=[val, -val])  # type: ignore[arg-type]

    pieces = _split_alternatives(cleaned)
    if len(pieces) < 2:
        return None
    var: sp.Symbol | None = None
    roots: list[sp.Expr] = []
    for piece in pieces:
        if piece.count("=") == 1 and not re.fullmatch(r"[A-Za-z]\s*=.+", piece):
            # e.g. "x - 5 = 0" inside "x = 0 or x - 5 = 0": solve that piece
            found = _solve_piece(piece)
            if found is None:
                return None
            piece_var, piece_roots = found
            if var is not None and piece_var != var:
                return None
            var = piece_var
            roots.extend(piece_roots)
            continue
        m = re.fullmatch(r"(?:([A-Za-z])\s*=\s*)?(.+)", piece)
        if not m:
            return None
        name, value = m.group(1), m.group(2)
        if "=" in value:
            return None
        if name:
            this_var = LOCAL_SYMBOLS[name]
            if var is not None and this_var != var:
                return None
            var = this_var  # type: ignore[assignment]
        elif var is None:
            return None
        val = evaluate(parse_expression(value))
        if val.free_symbols:
            return None
        roots.append(val)
    return ParsedLine(text, "roots", variable=var, roots=roots)


def parse_line(text: str) -> ParsedLine:
    """Parse one line of student work."""
    cleaned = normalise(text)
    if not cleaned:
        raise ParseError("empty line")
    if "==" in cleaned:
        raise ParseError("use a single '=' sign")
    roots = _parse_roots(cleaned)
    if roots is not None:
        roots.raw = text
        return roots
    if cleaned.startswith("="):
        return ParsedLine(text, "expression", expr=parse_expression(cleaned[1:]))
    if cleaned.count("=") == 1:
        left, right = cleaned.split("=")
        if not left.strip() or not right.strip():
            raise ParseError("one side of the '=' is empty")
        return ParsedLine(
            text,
            "equation",
            lhs=parse_expression(left),
            rhs=parse_expression(right),
        )
    if cleaned.count("=") > 1:
        # a chain like "2(x+3) = 2x + 6 = ..." -> treat the last part as the line
        chunks = [c for c in cleaned.split("=") if c.strip()]
        return ParsedLine(text, "expression", expr=parse_expression(chunks[-1]))
    return ParsedLine(text, "expression", expr=parse_expression(cleaned))


def parse_answer(text: str) -> sp.Expr | list[sp.Expr]:
    """Parse a short answer to a tutor question ("+7", "x = 5", "plus 7")."""
    words = {
        r"\bplus\b": "+",
        r"\bminus\b": "-",
        r"\bnegative\b": "-",
        r"\bpositive\b": "",
        r"\btimes\b": "*",
    }
    t = text.strip().lower()
    for pat, rep in words.items():
        t = re.sub(pat, rep, t)
    line = parse_line(t)
    if line.kind == "roots":
        return line.roots
    if line.kind == "equation":
        assert line.lhs is not None and line.rhs is not None
        # "x = 5" -> 5 ; "x = 2 , 3" handled above
        if isinstance(line.lhs, sp.Symbol):
            return evaluate(line.rhs)
        return evaluate(line.lhs - line.rhs)
    assert line.expr is not None
    return evaluate(line.expr)
