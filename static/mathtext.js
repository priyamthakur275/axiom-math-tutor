/* Convert the plain-text maths students type (or the vision model returns)
   into LaTeX for KaTeX — *without* changing what was written. We only change
   notation (^ → superscript, a/b → fraction, * → ·), never order or terms. */
(function () {
  "use strict";

  function matchParen(s, i) {
    // s[i] === "(" ; return index of matching ")"
    let depth = 0;
    for (let j = i; j < s.length; j++) {
      if (s[j] === "(") depth++;
      else if (s[j] === ")") { depth--; if (depth === 0) return j; }
    }
    return -1;
  }

  // Read an operand ending at position end (exclusive), going left.
  function operandLeft(s, end) {
    let j = end - 1;
    while (j >= 0 && s[j] === " ") j--;
    if (j < 0) return null;
    if (s[j] === ")") {
      let depth = 0;
      for (let k = j; k >= 0; k--) {
        if (s[k] === ")") depth++;
        else if (s[k] === "(") { depth--; if (depth === 0) {
          // include a function name / coefficient glued to the bracket, e.g. sqrt( or 3(
          let start = k;
          while (start > 0 && /[A-Za-z0-9.]/.test(s[start - 1])) start--;
          return { start, text: s.slice(start, j + 1) };
        } }
      }
      return null;
    }
    let start = j;
    while (start > 0 && /[A-Za-z0-9.^{}]/.test(s[start - 1])) start--;
    if (!/[A-Za-z0-9.}]/.test(s[j])) return null;
    return { start, text: s.slice(start, j + 1) };
  }

  function operandRight(s, begin) {
    let i = begin;
    while (i < s.length && s[i] === " ") i++;
    if (i >= s.length) return null;
    if (s[i] === "(") {
      const close = matchParen(s, i);
      if (close < 0) return null;
      let end = close + 1;
      if (s[end] === "^") { const r = operandRight(s, end + 1); if (r) end = r.end; }
      return { end, text: s.slice(i, end) };
    }
    let j = i;
    if (s[j] === "-") j++;
    while (j < s.length && /[A-Za-z0-9.]/.test(s[j])) j++;
    if (s[j] === "^") { const r = operandRight(s, j + 1); if (r) j = r.end; }
    if (j === i) return null;
    return { end: j, text: s.slice(i, j) };
  }

  function stripOuter(t) {
    t = t.trim();
    if (t[0] === "(" && matchParen(t, 0) === t.length - 1) return t.slice(1, -1);
    return t;
  }

  function convert(src) {
    let s = String(src || "")
      .replace(/−|–/g, "-").replace(/×|⋅|·/g, "*").replace(/÷/g, "/")
      .replace(/²/g, "^2").replace(/³/g, "^3").replace(/\*\*/g, "^").replace(/√/g, "sqrt");

    // sqrt(...) -> \sqrt{...}
    let guard = 0;
    while (s.indexOf("sqrt(") >= 0 && guard++ < 20) {
      const i = s.indexOf("sqrt(");
      const close = matchParen(s, i + 4);
      if (close < 0) break;
      s = s.slice(0, i) + "\\sqrt{" + convert(s.slice(i + 5, close)) + "}" + s.slice(close + 1);
    }
    // a/b -> \frac{a}{b}
    guard = 0;
    while (s.indexOf("/") >= 0 && guard++ < 20) {
      const i = s.indexOf("/");
      const L = operandLeft(s, i), R = operandRight(s, i + 1);
      if (!L || !R) { s = s.slice(0, i) + "\\div " + s.slice(i + 1); continue; }
      s = s.slice(0, L.start) + "\\frac{" + stripOuter(L.text) + "}{" + stripOuter(R.text) + "}" + s.slice(R.end);
    }
    // powers: ^(...) or ^token -> ^{...}
    s = s.replace(/\^\(([^()]*)\)/g, "^{$1}").replace(/\^(-?[A-Za-z0-9.]+)/g, "^{$1}");
    s = s.replace(/\*/g, " \\cdot ").replace(/±|\+-|\+\/-/g, "\\pm ")
      .replace(/\bor\b/g, "\\;\\text{or}\\;").replace(/\band\b/g, "\\;\\text{and}\\;")
      .replace(/\(/g, "\\left(").replace(/\)/g, "\\right)").replace(/\?/g, "\\,?\\,");
    return s;
  }

  function render(el, text, opts) {
    const tex = convert(text);
    try {
      window.katex.render(tex, el, Object.assign({ throwOnError: true, displayMode: false }, opts || {}));
    } catch (e) {
      el.textContent = text;
      el.classList.add("tex-fallback");
    }
  }

  window.MathText = { convert, render };
})();
