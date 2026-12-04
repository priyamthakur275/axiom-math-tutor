"""The hint ladder.

For every error type we have four levels, each a *different strategy*
(not the same hint reworded):

  1. point     - point at the line and ask one focused question
  2. probe     - a smaller sub-question whose answer we can check exactly
  3. concept   - a simpler explanation with a *different* example (+ visual)
  4. scaffold  - the student's own line with one blank to fill in

Level 5 ("show_step", built in session.py) shows only the corrected *step*,
never the final answer, and asks the student to finish.

Every text is filled with the evidence found by the math engine (the actual
term, bracket, number...), so hints are about *this* student's work. Text uses
$...$ for maths, rendered with KaTeX in the browser.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Probe:
    kind: str  # "math" | "choice"
    expected: str = ""  # SymPy-readable expression for math probes
    options: list[str] = field(default_factory=list)
    correct_option: int = -1

    def public(self) -> dict[str, Any]:
        """What the browser is allowed to see (never the expected answer)."""
        return {"kind": self.kind, "options": self.options}


@dataclass
class Hint:
    level: int
    strategy: str
    text: str
    probe: Probe | None = None
    visual: dict[str, Any] | None = None


STRATEGY_NAMES = {1: "point", 2: "probe", 3: "concept", 4: "scaffold", 5: "show_step"}


def tr(lang: str, en: str, hi: str) -> str:
    return hi if lang == "hi" else en


def side_name(side: str, lang: str) -> str:
    names = {
        "lhs": ("left side (LHS)", "बायाँ पक्ष (LHS)"),
        "rhs": ("right side (RHS)", "दायाँ पक्ष (RHS)"),
        "expr": ("expression", "व्यंजक"),
    }
    en, hi = names.get(side, (side, side))
    return tr(lang, en, hi)


def line_name(n: int | str, lang: str) -> str:
    n = int(n)
    if n == 0:
        return tr(lang, "the question", "प्रश्न")
    if n == -1:
        return tr(lang, "your new line", "आपकी नई पंक्ति")
    if n == -2:
        return tr(lang, "your previous line", "आपकी पिछली पंक्ति")
    return tr(lang, f"line {n}", f"पंक्ति {n}")


def _choice(options: list[str], correct: int) -> Probe:
    return Probe("choice", options=options, correct_option=correct)


def _math(expected: str) -> Probe:
    return Probe("math", expected=expected)


REWRITE = {
    "en": "Now rewrite {line} with that in mind.",
    "hi": "अब इसे ध्यान में रखकर {line} दोबारा लिखिए।",
}


# ---------------------------------------------------------------------------
# per-error ladders.  ctx keys: k (wrong line), p (previous line), var, lang


def _transposition(ev: dict, c: dict) -> list[Hint]:
    L = c["lang"]
    k, p = line_name(c["k"], L), line_name(c["p"], L)
    frm, to = side_name(ev["from_side"], L), side_name(ev["side"], L)
    t = ev["term"]
    if ev.get("combined"):
        # The moved term was merged into a number, so it is no longer visible in the line.
        where_en = (f"In {p} the term ${t}$ was on the {frm}. In **{k}** it has gone — it looks like it was "
                    f"moved to the {to} and combined there.")
        where_hi = f"{p} में ${t}$ {frm} पर था। **{k}** में वह नहीं दिखता — लगता है वह {to} पर जाकर जोड़ दिया गया।"
    else:
        where_en = f"Look at **{k}**. The term ${t}$ was on the {frm} in {p}, and now it is on the {to}."
        where_hi = f"**{k}** देखिए। ${t}$ {p} में {frm} पर था, अब {to} पर है।"
    return [
        Hint(1, "point", tr(L,
             f"{where_en} When a term crosses the $=$ sign, what happens to it?",
             f"{where_hi} जब कोई पद $=$ के पार जाता है, तो उसके साथ क्या होता है?"),
             _choice([tr(L, "It stays exactly the same", "वह बिल्कुल वैसा ही रहता है"),
                      tr(L, "Its sign changes (+ ↔ −)", "उसका चिह्न बदल जाता है (+ ↔ −)"),
                      tr(L, "It disappears", "वह गायब हो जाता है")], 1)),
        Hint(2, "probe", tr(L,
             f"So when ${t}$ moves from the {frm} to the {to}, what should it become?",
             f"तो जब ${t}$ {frm} से {to} पर जाता है, तो वह क्या बन जाना चाहिए?"),
             _math(ev["correct_term"])),
        Hint(3, "concept", tr(L,
             "Let's slow down. 'Moving a term' is really a shortcut for **doing the same thing to both sides**. "
             "Take $y + 4 = 10$. To remove the $+4$, subtract $4$ from *both* sides: "
             "$y + 4 - 4 = 10 - 4$, so $y = 10 - 4$. The $+4$ arrives on the other side as $-4$. "
             "Quick check: if $y - 6 = 2$, which is right?",
             "चलिए धीरे-धीरे समझते हैं। 'पद को पार ले जाना' असल में **दोनों पक्षों पर एक ही काम करने** का छोटा तरीका है। "
             "$y + 4 = 10$ लीजिए। $+4$ हटाने के लिए *दोनों* पक्षों से $4$ घटाइए: "
             "$y + 4 - 4 = 10 - 4$, यानी $y = 10 - 4$। $+4$ दूसरी ओर $-4$ बनकर पहुँचता है। "
             "छोटा सवाल: अगर $y - 6 = 2$ है, तो कौन सा सही है?"),
             _choice(["$y = 2 - 6$", "$y = 2 + 6$"], 1),
             {"type": "balance", "left": "y + 4", "right": "10", "op": "-4",
              "caption": tr(L, "Subtract 4 from both pans — the balance stays level.",
                            "दोनों पलड़ों से 4 घटाइए — तराज़ू बराबर रहता है।")}),
        Hint(4, "scaffold", tr(L,
             f"Here is your {k} with one box. Fill in the box: ${ev['blank_tex']}$",
             f"यह आपकी {k} है, एक खाली डिब्बे के साथ। डिब्बा भरिए: ${ev['blank_tex']}$"),
             _math(ev["blank_expected"])),
    ]


def _sign_slip(ev: dict, c: dict) -> list[Hint]:
    L = c["lang"]
    k, p = line_name(c["k"], L), line_name(c["p"], L)
    t = ev["term"]
    return [
        Hint(1, "point", tr(L,
             f"Compare **{k}** with {p}, term by term. Look at the sign of ${t}$. "
             "Did anything happen in this step that should change its sign?",
             f"**{k}** की तुलना {p} से, पद-दर-पद कीजिए। ${t}$ का चिह्न देखिए। "
             "क्या इस चरण में ऐसा कुछ हुआ जिससे इसका चिह्न बदलना चाहिए?"),
             _choice([tr(L, "Yes, its sign had to change", "हाँ, चिह्न बदलना था"),
                      tr(L, "No, it should have kept its sign", "नहीं, चिह्न वैसा ही रहना था")], 1)),
        Hint(2, "probe", tr(L,
             f"Right — so what should ${t}$ be in {k}?",
             f"ठीक — तो {k} में ${t}$ की जगह क्या होना चाहिए?"),
             _math(ev["correct_term"])),
        Hint(3, "concept", tr(L,
             "A sign only changes for a reason: the term crossed the $=$ sign, or it was multiplied by a "
             "negative number. If neither happened, the term copies across unchanged. "
             "Example: $3y - 5 + 2y$ becomes $5y - 5$ — the $-5$ just comes along. "
             "Which is right for $4y - 7 + y$?",
             "चिह्न किसी कारण से ही बदलता है: पद $=$ के पार गया हो, या किसी ऋणात्मक संख्या से गुणा हुआ हो। "
             "अगर ऐसा कुछ नहीं हुआ, तो पद वैसा ही उतरता है। उदाहरण: $3y - 5 + 2y$ बनता है $5y - 5$। "
             "$4y - 7 + y$ के लिए कौन सा सही है?"),
             _choice(["$5y + 7$", "$5y - 7$"], 1)),
        Hint(4, "scaffold", tr(L,
             f"Fill in the box in your {k}: ${ev['blank_tex']}$",
             f"अपनी {k} में डिब्बा भरिए: ${ev['blank_tex']}$"),
             _math(ev["blank_expected"])),
    ]


def _arithmetic(ev: dict, c: dict) -> list[Hint]:
    L = c["lang"]
    k, p = line_name(c["k"], L), line_name(c["p"], L)
    side = side_name(ev["side"], L)
    hints = [
        Hint(1, "point", tr(L,
             f"Your method in **{k}** is right — nice. But recheck the number ${ev['wrong']}$ on the {side}. "
             f"Work it out again from {p}.",
             f"**{k}** में आपका तरीका सही है। पर {side} पर ${ev['wrong']}$ दोबारा जाँचिए। "
             f"{p} से फिर से निकालिए।")),
    ]
    if ev.get("compute"):
        hints.append(Hint(2, "probe", tr(L, f"What is ${ev['compute']}$?", f"${ev['compute']}$ कितना होता है?"),
                          _math(ev["compute_value"])))
    else:
        hints.append(Hint(2, "probe", tr(L,
                          f"Fill in the box to get the {side} of {k} right: ${ev['blank_tex']}$",
                          f"{k} का {side} सही करने के लिए डिब्बा भरिए: ${ev['blank_tex']}$"),
                          _math(ev["blank_expected"])))
    hints.append(Hint(3, "concept", tr(L,
                      "Calculation slips happen to everyone. A good habit: do one operation at a time, and check "
                      "it backwards. For example, if you think $9 + 7 = 17$, check: $17 - 7 = 10$, not $9$ — so "
                      f"something is off. Try that backwards check on the {side} of {k}.",
                      "गणना की गलती सबसे होती है। अच्छी आदत: एक बार में एक ही क्रिया कीजिए, और उल्टा करके जाँचिए। "
                      "जैसे, अगर लगे $9 + 7 = 17$, तो जाँचिए: $17 - 7 = 10$, $9$ नहीं — यानी कुछ गड़बड़ है। "
                      f"{k} के {side} पर यही उल्टी जाँच कीजिए।")))
    hints.append(Hint(4, "scaffold", tr(L,
                      f"Fill in the box: ${ev['blank_tex']}$", f"डिब्बा भरिए: ${ev['blank_tex']}$"),
                      _math(ev["blank_expected"])))
    return hints


def _distribution(ev: dict, c: dict, negative: bool) -> list[Hint]:
    L = c["lang"]
    k = line_name(c["k"], L)
    br, f, last = ev["bracket"], ev["factor"], ev["last"]
    who = tr(L, "the minus sign" if negative else f"the ${f}$", "ऋण चिह्न" if negative else f"${f}$")
    concept_en = (
        "Let's test with plain numbers. $-(5 - 2) = -(3) = -3$. Opening it as $-5 - 2$ gives $-7$ ✗. "
        "Opening it as $-5 + 2$ gives $-3$ ✓. So the minus must reach **every** term: $-(a - b) = -a + b$. "
        "Which is right for $-(y - 4)$?"
        if negative else
        "Think of $3(y + 2)$ as three groups of $(y + 2)$: $(y + 2) + (y + 2) + (y + 2) = 3y + 6$. "
        "Every term in the bracket gets counted three times. Which is right for $4(y + 5)$?"
    )
    concept_hi = (
        "सीधी संख्याओं से जाँचते हैं। $-(5 - 2) = -(3) = -3$। इसे $-5 - 2$ खोलें तो $-7$ आता है ✗। "
        "$-5 + 2$ खोलें तो $-3$ ✓। यानी ऋण चिह्न **हर** पद तक पहुँचना चाहिए: $-(a - b) = -a + b$। "
        "$-(y - 4)$ के लिए कौन सा सही है?"
        if negative else
        "$3(y + 2)$ को $(y + 2)$ के तीन समूह समझिए: $(y + 2) + (y + 2) + (y + 2) = 3y + 6$। "
        "कोष्ठक का हर पद तीन बार गिना जाता है। $4(y + 5)$ के लिए कौन सा सही है?"
    )
    concept_probe = _choice(["$-y - 4$", "$-y + 4$"], 1) if negative else _choice(["$4y + 5$", "$4y + 20$"], 1)
    visual = ({"type": "substitute", "rows": [["$-(5 - 2)$", "$-3$"], ["$-5 - 2$", "$-7$ ✗"], ["$-5 + 2$", "$-3$ ✓"]]}
              if negative else {"type": "groups", "count": 3, "item": "y + 2"})
    return [
        Hint(1, "point", tr(L,
             f"Look at how you opened ${br}$ in **{k}**. When you multiply out a bracket, which terms does {who} multiply?",
             f"**{k}** में आपने ${br}$ कैसे खोला, देखिए। कोष्ठक खोलते समय {who} किन पदों से गुणा होता है?"),
             _choice([tr(L, "Only the first term inside", "केवल अंदर का पहला पद"),
                      tr(L, "Every term inside the bracket", "कोष्ठक के अंदर का हर पद")], 1)),
        Hint(2, "probe", tr(L,
             f"So what is $({f}) \\times ({last})$?", f"तो $({f}) \\times ({last})$ कितना है?"),
             _math(ev["blank_expected"])),
        Hint(3, "concept", tr(L, concept_en, concept_hi), concept_probe, visual),
        Hint(4, "scaffold", tr(L, f"Fill in the box: ${ev['blank_tex']}$", f"डिब्बा भरिए: ${ev['blank_tex']}$"),
             _math(ev["blank_expected"])),
    ]


def _square(ev: dict, c: dict) -> list[Hint]:
    L = c["lang"]
    k = line_name(c["k"], L)
    a, b, sq = ev["a"], ev["b"], ev["square"]
    return [
        Hint(1, "point", tr(L,
             f"In **{k}** you expanded ${sq}$. Squaring means multiplying the bracket by itself: "
             f"$({a} + {b})({a} + {b})$. How many products do you get before combining?",
             f"**{k}** में आपने ${sq}$ खोला। वर्ग का मतलब है कोष्ठक को खुद से गुणा करना: "
             f"$({a} + {b})({a} + {b})$। जोड़ने से पहले कितने गुणनफल बनते हैं?"),
             _choice([tr(L, "2 products", "2 गुणनफल"), tr(L, "4 products", "4 गुणनफल")], 1)),
        Hint(2, "probe", tr(L,
             f"Let's test with numbers. Put ${ev['test_point']}$. What is ${ev['test_square_num']}$? "
             f"(Your version gives ${ev['test_wrong']}$ there.)",
             f"संख्याओं से जाँचते हैं। ${ev['test_point']}$ रखिए। ${ev['test_square_num']}$ कितना है? "
             f"(आपका रूप वहाँ ${ev['test_wrong']}$ देता है।)"),
             _math(ev["test_value"])),
        Hint(3, "concept", tr(L,
             f"Picture a square with side ${a} + {b}$. Its area splits into four pieces: ${a}^2$, two rectangles "
             f"${a}\\cdot{b}$, and ${b}^2$. Writing only ${a}^2 + {b}^2$ forgets the two rectangles. "
             "So which is right for $(y + 2)^2$?",
             f"भुजा ${a} + {b}$ वाला एक वर्ग सोचिए। उसका क्षेत्रफल चार हिस्सों में बँटता है: ${a}^2$, दो आयत "
             f"${a}\\cdot{b}$, और ${b}^2$। केवल ${a}^2 + {b}^2$ लिखने से दोनों आयत छूट जाते हैं। "
             "$(y + 2)^2$ के लिए कौन सा सही है?"),
             _choice(["$y^2 + 4$", "$y^2 + 4y + 4$"], 1),
             {"type": "area_square", "a": a, "b": b}),
        Hint(4, "scaffold", tr(L, f"Fill in the missing middle term: ${ev['blank_tex']}$",
                               f"बीच का छूटा हुआ पद भरिए: ${ev['blank_tex']}$"),
             _math(ev["blank_expected"])),
    ]


def _fractions(ev: dict, c: dict) -> list[Hint]:
    L = c["lang"]
    k = line_name(c["k"], L)
    return [
        Hint(1, "point", tr(L,
             f"In **{k}** you added ${ev['f1']}$ and ${ev['f2']}$ by adding the tops and adding the bottoms. "
             "Can fractions with different denominators be added like that?",
             f"**{k}** में आपने ${ev['f1']}$ और ${ev['f2']}$ को ऊपर-ऊपर और नीचे-नीचे जोड़कर जोड़ा। "
             "क्या अलग हर वाली भिन्नें ऐसे जोड़ी जा सकती हैं?"),
             _choice([tr(L, "Yes, add tops and add bottoms", "हाँ, अंश और हर अलग-अलग जोड़ दो"),
                      tr(L, "No — first make the denominators equal", "नहीं — पहले हर बराबर करो")], 1)),
        Hint(2, "probe", tr(L, f"What is the LCM of ${ev['b']}$ and ${ev['d']}$?",
                            f"${ev['b']}$ और ${ev['d']}$ का LCM क्या है?"),
             _math(ev.get("lcm") or "0")),
        Hint(3, "concept", tr(L,
             "Try your rule on $\\frac{1}{2} + \\frac{1}{2}$: tops $1+1$, bottoms $2+2$ gives $\\frac{2}{4} = \\frac{1}{2}$. "
             "But two halves make one whole! Fractions are pieces of same-sized wholes, so we first cut them into "
             "equal-sized pieces (a common denominator), then count. What is $\\frac{1}{2} + \\frac{1}{2}$?",
             "अपना नियम $\\frac{1}{2} + \\frac{1}{2}$ पर आज़माइए: अंश $1+1$, हर $2+2$, यानी $\\frac{2}{4} = \\frac{1}{2}$। "
             "पर दो आधे मिलकर एक पूरा बनते हैं! पहले टुकड़ों को बराबर आकार का बनाते हैं (समान हर), फिर गिनते हैं। "
             "$\\frac{1}{2} + \\frac{1}{2}$ कितना है?"),
             _math("1"), {"type": "fraction_bars", "parts": [2, 2]}),
        Hint(4, "scaffold", tr(L, f"Rewrite the first fraction over the LCM: ${ev.get('blank_tex', '')}$",
                               f"पहली भिन्न को LCM वाले हर में लिखिए: ${ev.get('blank_tex', '')}$"),
             _math(ev.get("blank_expected", "0"))),
    ]


def _exponents(ev: dict, c: dict, power_of_power: bool) -> list[Hint]:
    L = c["lang"]
    k = line_name(c["k"], L)
    b, m, n = ev["base"], ev["m"], ev["n"]
    if power_of_power:
        q_en, q_hi = f"$({b}^{{{m}}})^{{{n}}}$ means ${n}$ copies of ${b}^{{{m}}}$ multiplied together. Do the exponents add or multiply?", \
            f"$({b}^{{{m}}})^{{{n}}}$ का मतलब ${b}^{{{m}}}$ की ${n}$ प्रतियाँ आपस में गुणा। घातांक जुड़ते हैं या गुणा होते हैं?"
        opts, correct = [tr(L, "Add", "जुड़ते हैं"), tr(L, "Multiply", "गुणा होते हैं")], 1
        ex_en, ex_hi = "$(2^2)^3 = 4^3 = 64 = 2^6$, not $2^5$.", "$(2^2)^3 = 4^3 = 64 = 2^6$, $2^5$ नहीं।"
    else:
        q_en, q_hi = f"In **{k}**: ${b}^{{{m}}}\\cdot{b}^{{{n}}}$. When you multiply powers of the same base, do the exponents add or multiply?", \
            f"**{k}** में: ${b}^{{{m}}}\\cdot{b}^{{{n}}}$। समान आधार की घातों को गुणा करते समय घातांक जुड़ते हैं या गुणा होते हैं?"
        opts, correct = [tr(L, "Multiply", "गुणा होते हैं"), tr(L, "Add", "जुड़ते हैं")], 1
        ex_en, ex_hi = "$2^2 \\cdot 2^3 = 4 \\cdot 8 = 32 = 2^5$, not $2^6 = 64$.", "$2^2 \\cdot 2^3 = 4 \\cdot 8 = 32 = 2^5$, $2^6 = 64$ नहीं।"
    return [
        Hint(1, "point", tr(L, q_en, q_hi), _choice(opts, correct)),
        Hint(2, "probe", tr(L,
             f"Write it out as repeated multiplication of ${b}$. How many ${b}$'s are there altogether?",
             f"इसे ${b}$ के बार-बार गुणा के रूप में लिखिए। कुल कितने ${b}$ हैं?"),
             _math(ev["blank_expected"])),
        Hint(3, "concept", tr(L, f"Check with numbers: {ex_en} So the exponent you need is ...?",
                              f"संख्याओं से जाँचिए: {ex_hi} तो आपको कौन सा घातांक चाहिए?"),
             _math(ev["blank_expected"])),
        Hint(4, "scaffold", tr(L, f"Fill in the box: ${ev['blank_tex']}$", f"डिब्बा भरिए: ${ev['blank_tex']}$"),
             _math(ev["blank_expected"])),
    ]


def _one_side(ev: dict, c: dict) -> list[Hint]:
    L = c["lang"]
    k = line_name(c["k"], L)
    side = side_name(ev["side"], L)
    op_en = {"multiplied": f"multiplied the {side} by", "divided": f"divided the {side} by",
             "added": f"added to the {side}", "subtracted": f"subtracted from the {side}"}[ev["op"]]
    op_hi = {"multiplied": f"{side} को इससे गुणा किया:", "divided": f"{side} को इससे भाग दिया:",
             "added": f"{side} में जोड़ा:", "subtracted": f"{side} से घटाया:"}[ev["op"]]
    return [
        Hint(1, "point", tr(L,
             f"In **{k}** you {op_en} ${ev['amount']}$, but the other side (${ev['untouched']}$) stayed the same. "
             "Does an equation stay true if only one side changes?",
             f"**{k}** में आपने {op_hi} ${ev['amount']}$, पर दूसरा पक्ष (${ev['untouched']}$) वैसा ही रहा। "
             "क्या केवल एक पक्ष बदलने पर समीकरण सही रहता है?"),
             _choice([tr(L, "Yes", "हाँ"), tr(L, "No — both sides need the same operation", "नहीं — दोनों पक्षों पर एक ही क्रिया चाहिए")], 1)),
        Hint(2, "probe", tr(L,
             f"So the other side ${ev['untouched']}$ must get the same treatment. What does it become?",
             f"तो दूसरे पक्ष ${ev['untouched']}$ पर भी वही करना होगा। वह क्या बनेगा?"),
             _math(ev["blank_expected"])),
        Hint(3, "concept", tr(L,
             "An equation is a balance. If you double what's on one pan, you must double the other pan too, "
             "or it tips. Example: $\\frac{y}{2} = 5$. Multiply **both** sides by 2: $y = 10$. "
             "For $\\frac{y}{4} = 3$, what is $y$?",
             "समीकरण एक तराज़ू है। एक पलड़े पर जो है उसे दोगुना करें, तो दूसरे को भी दोगुना करना होगा, "
             "वरना तराज़ू झुक जाएगा। उदाहरण: $\\frac{y}{2} = 5$। **दोनों** पक्षों को 2 से गुणा: $y = 10$। "
             "$\\frac{y}{4} = 3$ में $y$ कितना है?"),
             _math("12"),
             {"type": "balance", "left": "y/2", "right": "5", "op": "×2",
              "caption": tr(L, "Same operation on both pans.", "दोनों पलड़ों पर एक ही क्रिया।")}),
        Hint(4, "scaffold", tr(L, f"Fill in the box: ${ev['blank_tex']}$", f"डिब्बा भरिए: ${ev['blank_tex']}$"),
             _math(ev["blank_expected"])),
    ]


def _inverse(ev: dict, c: dict) -> list[Hint]:
    L = c["lang"]
    k, p = line_name(c["k"], L), line_name(c["p"], L)
    a = ev["amount"]
    div = ev["correct_op"] == "divide"
    return [
        Hint(1, "point", tr(L,
             f"{p.capitalize()} says ${ev['lhs']} = {ev['rhs']}$. In **{k}** the two sides got *different* "
             f"operations. To free the unknown, what should you do to **both** sides?",
             f"{p} कहता है ${ev['lhs']} = {ev['rhs']}$। **{k}** में दोनों पक्षों पर *अलग-अलग* क्रियाएँ हुईं। "
             "अज्ञात को अलग करने के लिए **दोनों** पक्षों पर क्या करना चाहिए?"),
             _choice([tr(L, f"Multiply both sides by {a}", f"दोनों पक्षों को {a} से गुणा"),
                      tr(L, f"Divide both sides by {a}", f"दोनों पक्षों को {a} से भाग")], 1 if div else 0)),
        Hint(2, "probe", tr(L,
             f"Good. Now do that same operation to ${ev['rhs']}$. What do you get?",
             f"अच्छा। अब यही क्रिया ${ev['rhs']}$ पर कीजिए। क्या मिला?"),
             _math(ev["rhs_result"])),
        Hint(3, "concept", tr(L,
             "Whatever you do to one side, do **exactly the same** to the other — not the opposite. "
             "$5y = 35$: divide both sides by 5 → $y = 7$. Check: $5 \\times 7 = 35$ ✓. "
             "For $3y = 24$, what is $y$?",
             "एक पक्ष पर जो करें, दूसरे पर **बिल्कुल वही** करें — उल्टा नहीं। "
             "$5y = 35$: दोनों पक्षों को 5 से भाग → $y = 7$। जाँच: $5 \\times 7 = 35$ ✓। "
             "$3y = 24$ में $y$ कितना है?"),
             _math("8"),
             {"type": "balance", "left": "5y", "right": "35", "op": "÷5",
              "caption": tr(L, "Divide both pans by 5.", "दोनों पलड़ों को 5 से भाग दीजिए।")}),
        Hint(4, "scaffold", tr(L, f"Fill in the box: ${ev['blank_tex']}$", f"डिब्बा भरिए: ${ev['blank_tex']}$"),
             _math(ev["blank_expected"])),
    ]


def _partial_division(ev: dict, c: dict) -> list[Hint]:
    L = c["lang"]
    k = line_name(c["k"], L)
    n, kept = ev["k"], ev["kept_tex"]
    side = side_name(ev["side"], L)
    return [
        Hint(1, "point", tr(L,
             f"In **{k}** you divided by ${n}$. Did **every** term on the {side} get divided by ${n}$?",
             f"**{k}** में आपने ${n}$ से भाग दिया। क्या {side} के **हर** पद को ${n}$ से भाग मिला?"),
             _choice([tr(L, "Yes, every term", "हाँ, हर पद को"),
                      tr(L, f"No, ${kept}$ was not divided", f"नहीं, ${kept}$ को भाग नहीं दिया")], 1)),
        Hint(2, "probe", tr(L,
             f"Right. What is ${kept} \\div {n}$?",
             f"सही। ${kept} \\div {n}$ कितना है?"),
             _math(ev["kept_div"])),
        Hint(3, "concept", tr(L,
             "Dividing a side by a number means dividing **every term** on it, not just the one with the unknown. "
             "$6y + 9 = 15$: divide by 3 → $2y + 3 = 5$ (not $2y + 9 = 5$). "
             "In $4y + 8 = 20$, what does the $8$ become after dividing by 4?",
             "किसी पक्ष को किसी संख्या से भाग देने का मतलब है उसके **हर पद** को भाग देना, सिर्फ़ अज्ञात वाले पद को नहीं। "
             "$6y + 9 = 15$: 3 से भाग → $2y + 3 = 5$ ($2y + 9 = 5$ नहीं)। "
             "$4y + 8 = 20$ में 4 से भाग देने पर $8$ क्या बनता है?"),
             _math("2"),
             {"type": "balance", "left": "6y + 9", "right": "15", "op": "÷3",
              "caption": tr(L, "Divide everything in both pans by 3.", "दोनों पलड़ों की हर चीज़ को 3 से भाग दीजिए।")}),
        Hint(4, "scaffold", tr(L, f"Fill in the box: ${ev['blank_tex']}$", f"डिब्बा भरिए: ${ev['blank_tex']}$"),
             _math(ev["blank_expected"])),
    ]


def _cross(ev: dict, c: dict) -> list[Hint]:
    L = c["lang"]
    k = line_name(c["k"], L)
    a, b, cc, d = ev["a"], ev["b"], ev["c"], ev["d"]
    return [
        Hint(1, "point", tr(L,
             f"In **{k}** you cross-multiplied $\\frac{{{a}}}{{{b}}} = \\frac{{{cc}}}{{{d}}}$. Which pairing is correct?",
             f"**{k}** में आपने $\\frac{{{a}}}{{{b}}} = \\frac{{{cc}}}{{{d}}}$ में तिरछा गुणा किया। सही जोड़ी कौन सी है?"),
             _choice([f"$({a})({d}) = ({b})({cc})$", f"$({a})({cc}) = ({b})({d})$"], 0)),
        Hint(2, "probe", tr(L, f"What is $({b}) \\times ({cc})$?", f"$({b}) \\times ({cc})$ कितना है?"),
             _math(ev["blank_expected"])),
        Hint(3, "concept", tr(L,
             "Cross-multiplying is just multiplying both sides by both denominators. "
             "$\\frac{y}{3} = \\frac{4}{6}$: multiply both sides by $3 \\times 6$ → $6y = 12$. "
             "Each top ends up multiplied by the *other side's* bottom. For $\\frac{y}{2} = \\frac{5}{10}$, what is $10y$?",
             "तिरछा गुणा असल में दोनों पक्षों को दोनों हरों से गुणा करना है। "
             "$\\frac{y}{3} = \\frac{4}{6}$: दोनों पक्षों को $3 \\times 6$ से गुणा → $6y = 12$। "
             "हर अंश *दूसरी ओर के* हर से गुणा होता है। $\\frac{y}{2} = \\frac{5}{10}$ में $10y$ कितना है?"),
             _math("10")),
        Hint(4, "scaffold", tr(L, f"Fill in the box: ${ev['blank_tex']}$", f"डिब्बा भरिए: ${ev['blank_tex']}$"),
             _math(ev["blank_expected"])),
    ]


def _divide_by_variable(ev: dict, c: dict) -> list[Hint]:
    L = c["lang"]
    k, v = line_name(c["k"], L), c["var"]
    g = ev["divisor"]
    return [
        Hint(1, "point", tr(L,
             f"In **{k}** you divided both sides by ${g}$. Is it always safe to divide by ${g}$? "
             f"Think about what happens if ${g} = 0$.",
             f"**{k}** में आपने दोनों पक्षों को ${g}$ से भाग दिया। क्या ${g}$ से भाग देना हमेशा ठीक है? "
             f"सोचिए अगर ${g} = 0$ हो तो क्या होगा।"),
             _choice([tr(L, "Yes, always safe", "हाँ, हमेशा ठीक है"),
                      tr(L, "No — if it can be 0, a solution might get lost", "नहीं — अगर वह 0 हो सकता है, तो कोई हल खो सकता है")], 1)),
        Hint(2, "probe", tr(L,
             f"What value of ${v}$ makes ${g}$ equal to $0$? (Then check: does that value work in the original equation?)",
             f"${v}$ का कौन सा मान ${g}$ को $0$ बनाता है? (फिर जाँचिए: क्या वह मान मूल समीकरण में सही बैठता है?)"),
             _math(ev["lost_value"] or "0")),
        Hint(3, "concept", tr(L,
             "Here's a similar one: $y^2 = 3y$. Dividing by $y$ gives $y = 3$ — but $y = 0$ also works, "
             "because $0^2 = 3 \\cdot 0$. Dividing by $y$ silently assumed $y \\neq 0$ and threw that answer away. "
             "The safe way: bring everything to one side, $y^2 - 3y = 0$, and **factorise**: $y(y - 3) = 0$. "
             "Now try the safe way on your equation. What do you factor out of "
             f"${ev['zero_form']}$?",
             "एक मिलता-जुलता सवाल: $y^2 = 3y$। $y$ से भाग देने पर $y = 3$ — पर $y = 0$ भी सही है, "
             "क्योंकि $0^2 = 3 \\cdot 0$। $y$ से भाग देते समय हमने चुपचाप मान लिया कि $y \\neq 0$, और वह हल फेंक दिया। "
             "सुरक्षित तरीका: सब कुछ एक तरफ़ लाइए, $y^2 - 3y = 0$, और **गुणनखंड** कीजिए: $y(y - 3) = 0$। "
             f"अब अपने समीकरण पर यही तरीका अपनाइए। ${ev['zero_form']}$ में से क्या बाहर निकलेगा?"),
             _math(ev.get("divisor_expr", "x"))),
        Hint(4, "scaffold", tr(L, f"Fill in the box: ${ev['blank_tex']}$", f"डिब्बा भरिए: ${ev['blank_tex']}$"),
             _math(ev["blank_expected"])),
    ]


def _plus_minus(ev: dict, c: dict) -> list[Hint]:
    L = c["lang"]
    k, v = line_name(c["k"], L), c["var"]
    return [
        Hint(1, "point", tr(L,
             f"In **{k}** you found ${v} = {ev['kept']}$. Is ${ev['kept']}$ the only number whose square is ${ev['square']}$?",
             f"**{k}** में आपको ${v} = {ev['kept']}$ मिला। क्या ${ev['kept']}$ ही अकेली संख्या है जिसका वर्ग ${ev['square']}$ है?"),
             _choice([tr(L, "Yes, it's the only one", "हाँ, बस यही"), tr(L, "No, there's another", "नहीं, एक और है")], 1)),
        Hint(2, "probe", tr(L,
             f"Which other number, multiplied by itself, gives ${ev['square']}$?",
             f"कौन सी दूसरी संख्या, खुद से गुणा करने पर ${ev['square']}$ देती है?"),
             _math(ev["other"])),
        Hint(3, "concept", tr(L,
             "A negative times a negative is positive: $(-3) \\times (-3) = 9$, just like $3 \\times 3 = 9$. "
             "So $y^2 = 9$ has **two** answers, $y = 3$ and $y = -3$, written $y = \\pm 3$. "
             "What are the answers to $y^2 = 16$? (Write both.)",
             "ऋण × ऋण = धन: $(-3) \\times (-3) = 9$, ठीक $3 \\times 3 = 9$ की तरह। "
             "इसलिए $y^2 = 9$ के **दो** हल हैं, $y = 3$ और $y = -3$, यानी $y = \\pm 3$। "
             "$y^2 = 16$ के हल क्या हैं? (दोनों लिखिए।)"),
             Probe("math", expected="[4, -4]")),
        Hint(4, "scaffold", tr(L, f"Fill in the box: ${ev['blank_tex']}$", f"डिब्बा भरिए: ${ev['blank_tex']}$"),
             _math(ev["blank_expected"])),
    ]


def _lost(ev: dict, c: dict) -> list[Hint]:
    L = c["lang"]
    k, p = line_name(c["k"], L), line_name(c["p"], L)
    return [
        Hint(1, "point", tr(L,
             f"{p.capitalize()} has {ev['count_prev']} solutions, but **{k}** keeps only {ev['count_curr']}. "
             "If a product of two brackets is 0, which bracket has to be 0?",
             f"{p} के {ev['count_prev']} हल हैं, पर **{k}** में केवल {ev['count_curr']} बचा। "
             "अगर दो कोष्ठकों का गुणनफल 0 है, तो कौन सा कोष्ठक 0 होना चाहिए?"),
             _choice([tr(L, "Only the first one", "केवल पहला"),
                      tr(L, "Either one — so check each bracket", "कोई भी — इसलिए हर कोष्ठक जाँचिए")], 1)),
        Hint(2, "probe", tr(L, "At most how many solutions can a quadratic equation have?",
                            "एक द्विघात समीकरण के अधिक से अधिक कितने हल हो सकते हैं?"), _math("2")),
        Hint(3, "concept", tr(L,
             "Zero-product rule: if $A \\times B = 0$, then $A = 0$ **or** $B = 0$. "
             "Example: $(y - 1)(y + 4) = 0$ gives $y - 1 = 0$ or $y + 4 = 0$, so $y = 1$ or $y = -4$. "
             f"Go back to {p} and set **each** bracket to zero.",
             "शून्य-गुणनफल नियम: अगर $A \\times B = 0$, तो $A = 0$ **या** $B = 0$। "
             "उदाहरण: $(y - 1)(y + 4) = 0$ से $y - 1 = 0$ या $y + 4 = 0$, यानी $y = 1$ या $y = -4$। "
             f"{p} पर वापस जाइए और **हर** कोष्ठक को शून्य रखिए।")),
        Hint(4, "scaffold", tr(L,
             f"You already have ${ev['kept']}$. Write the full answer as '{c['var']} = … or {c['var']} = …'.",
             f"आपके पास ${ev['kept']}$ पहले से है। पूरा उत्तर '{c['var']} = … या {c['var']} = …' के रूप में लिखिए।")),
    ]


def _gained(ev: dict, c: dict) -> list[Hint]:
    L = c["lang"]
    k, p, v = line_name(c["k"], L), line_name(c["p"], L), c["var"]
    return [
        Hint(1, "point", tr(L,
             f"**{k}** has an answer, ${v} = {ev['extra']}$, that {p} doesn't have. Substitute it into {p}. Does it work?",
             f"**{k}** में एक हल ${v} = {ev['extra']}$ है जो {p} में नहीं है। इसे {p} में रखिए। क्या यह सही बैठता है?"),
             _choice([tr(L, "Yes", "हाँ"), tr(L, "No", "नहीं")], 1)),
        Hint(2, "concept", tr(L,
             "Some moves — multiplying both sides by something that can be zero, or squaring both sides — can create "
             "'fake' answers. That's why we always check answers in the original equation. Which move did you make "
             f"between {p} and {k}?",
             "कुछ क्रियाएँ — दोनों पक्षों को ऐसी चीज़ से गुणा करना जो शून्य हो सकती है, या दोनों का वर्ग करना — 'नकली' हल "
             "बना सकती हैं। इसलिए हम हमेशा मूल समीकरण में हल जाँचते हैं। "
             f"{p} और {k} के बीच आपने कौन सी क्रिया की?")),
        Hint(3, "concept", tr(L, f"Redo the step from {p}, one operation at a time, and check each new answer in {p}.",
                              f"{p} से चरण दोबारा कीजिए, एक बार में एक क्रिया, और हर नया हल {p} में जाँचिए।")),
        Hint(4, "scaffold", tr(L, f"Rewrite {k} so that it has exactly the same solutions as {p}.",
                               f"{k} को ऐसे लिखिए कि उसके हल ठीक {p} जैसे हों।")),
    ]


def _domain(ev: dict, c: dict) -> list[Hint]:
    L = c["lang"]
    v = c["var"]
    return [
        Hint(1, "point", tr(L,
             f"Your answer is ${v} = {ev['value']}$. Put it into the denominator ${ev['denominator']}$ of the "
             "original equation. What do you get?",
             f"आपका उत्तर ${v} = {ev['value']}$ है। इसे मूल समीकरण के हर ${ev['denominator']}$ में रखिए। क्या मिला?"),
             _math("0")),
        Hint(2, "probe", tr(L, "Can we divide by zero?", "क्या हम शून्य से भाग दे सकते हैं?"),
             _choice([tr(L, "Yes", "हाँ"), tr(L, "No", "नहीं")], 1)),
        Hint(3, "concept", tr(L,
             f"When you multiplied both sides by ${ev['denominator']}$, you were assuming it isn't zero. "
             "So any 'answer' that makes a denominator zero must be rejected. "
             f"Is ${v} = {ev['value']}$ allowed?",
             f"जब आपने दोनों पक्षों को ${ev['denominator']}$ से गुणा किया, तो मान लिया कि यह शून्य नहीं है। "
             "इसलिए जो 'हल' किसी हर को शून्य बनाए, उसे अस्वीकार करना होगा। "
             f"क्या ${v} = {ev['value']}$ मान्य है?"),
             _choice([tr(L, "Yes, keep it", "हाँ, रखिए"), tr(L, "No, reject it", "नहीं, अस्वीकार कीजिए")], 1)),
        Hint(4, "scaffold", tr(L,
             "After rejecting it, how many valid answers are left? If none, write 'no solution'.",
             "उसे हटाने के बाद कितने मान्य हल बचे? अगर कोई नहीं, तो 'no solution' लिखिए।")),
    ]


def _invalid(ev: dict, c: dict) -> list[Hint]:
    L = c["lang"]
    k, p = line_name(c["k"], L), line_name(c["p"], L)
    return [
        Hint(1, "point", tr(L,
             f"Something changes between {p} and **{k}** that isn't allowed — the two lines don't have the same "
             "solutions. Compare them term by term. Was the same operation done to both sides?",
             f"{p} और **{k}** के बीच कुछ ऐसा बदला है जो मान्य नहीं — दोनों पंक्तियों के हल अलग हैं। "
             "पद-दर-पद तुलना कीजिए। क्या दोनों पक्षों पर एक ही क्रिया हुई?")),
        Hint(2, "probe", tr(L,
             f"Let's take a smaller step. Starting from {p}, do just **one** operation and write the new line.",
             f"छोटा कदम लेते हैं। {p} से शुरू करके केवल **एक** क्रिया कीजिए और नई पंक्ति लिखिए।")),
        Hint(3, "concept", tr(L,
             "Every new line must be the *same* equation in a new form. Allowed moves: add/subtract the same "
             "thing on both sides, multiply/divide both sides by the same non-zero number, or simplify one side. "
             f"Which allowed move gets you from {p} closer to the answer?",
             "हर नई पंक्ति *वही* समीकरण नए रूप में होनी चाहिए। मान्य क्रियाएँ: दोनों पक्षों में एक ही चीज़ जोड़ना/घटाना, "
             "दोनों को एक ही शून्येतर संख्या से गुणा/भाग, या किसी एक पक्ष को सरल करना। "
             f"कौन सी मान्य क्रिया {p} से उत्तर के पास ले जाती है?")),
        Hint(4, "scaffold", tr(L, f"Rewrite {k} using one allowed move from {p}.",
                               f"{p} से एक मान्य क्रिया करके {k} दोबारा लिखिए।")),
    ]


LADDERS = {
    "transposition_sign": _transposition,
    "sign_slip": _sign_slip,
    "arithmetic_slip": _arithmetic,
    "negative_distribution": lambda e, c: _distribution(e, c, True),
    "distribution_first_term_only": lambda e, c: _distribution(e, c, False),
    "square_of_sum": _square,
    "fraction_addition": _fractions,
    "exponent_product": lambda e, c: _exponents(e, c, False),
    "power_of_power": lambda e, c: _exponents(e, c, True),
    "one_side_only": _one_side,
    "inverse_operation": _inverse,
    "partial_division": _partial_division,
    "cross_multiplication": _cross,
    "divide_by_variable": _divide_by_variable,
    "missing_plus_minus": _plus_minus,
    "lost_solution": _lost,
    "gained_solution": _gained,
    "domain_violation": _domain,
    "invalid_step": _invalid,
}


def build_hint(error_type: str, evidence: dict, level: int, ctx: dict) -> Hint:
    """Return the hint for this error at this level (levels 1-4)."""
    ladder = LADDERS.get(error_type, _invalid)(evidence, ctx)
    level = max(1, min(level, len(ladder)))
    return ladder[level - 1]
