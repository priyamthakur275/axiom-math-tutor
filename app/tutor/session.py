"""The tutoring state machine.

Phases
------
    TUTORING  -> the student is repairing the first broken line
    FINISHING -> the broken line is fixed; the student continues to the answer
    CHECK     -> one fresh question to verify understanding
    DONE      -> finished (understanding verified, or honestly flagged)
    HANDOFF   -> hint ladder exhausted; we stop and suggest a teacher, without
                 revealing the answer

Hint level (1..5) only moves *up* on evidence of difficulty: a wrong probe
answer, a wrong rewrite, "another hint", "explain simpler" or "I'm confused".
"Simpler" and "confused" jump straight to the concept level (3), because
repeating a pointer that already failed does not help. Repeating the *same*
mistake also jumps to the concept level (targeted misconception repair).
Everything is bounded: after level 5 the session hands off instead of looping.
"""

from __future__ import annotations

import hashlib
import re
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any

import sympy as sp

from ..math_engine.diagnosis import Diagnosis, ErrorFinding, LineInput, check_replacement, diagnose
from ..math_engine.equivalence import is_solved_form
from ..math_engine.parsing import ParseError, evaluate, normalise, parse_answer, parse_line
from .checks import Check, grade, make_check
from .hints import STRATEGY_NAMES, Hint, Probe, build_hint, line_name, tr

MAX_LEVEL = 5

ERROR_LABELS: dict[str, tuple[str, str]] = {
    "transposition_sign": ("Sign not changed when a term crossed '='", "'=' पार करते समय पद का चिह्न नहीं बदला"),
    "sign_slip": ("A term's sign changed without a reason", "बिना कारण पद का चिह्न बदल गया"),
    "arithmetic_slip": ("Calculation slip", "गणना की गलती"),
    "negative_distribution": ("Minus sign not applied to every term in the bracket", "ऋण चिह्न कोष्ठक के हर पद पर नहीं लगा"),
    "distribution_first_term_only": ("Only the first term in the bracket was multiplied", "कोष्ठक का केवल पहला पद गुणा हुआ"),
    "square_of_sum": ("(a + b)² written as a² + b²", "(a + b)² को a² + b² लिखा"),
    "fraction_addition": ("Fractions added top+top, bottom+bottom", "भिन्नें अंश+अंश, हर+हर से जोड़ीं"),
    "exponent_product": ("Exponents multiplied instead of added", "घातांक जोड़ने की जगह गुणा किए"),
    "power_of_power": ("Exponents added instead of multiplied", "घातांक गुणा करने की जगह जोड़े"),
    "one_side_only": ("Operation done to only one side", "क्रिया केवल एक पक्ष पर की"),
    "inverse_operation": ("Opposite operations on the two sides", "दोनों पक्षों पर उल्टी क्रियाएँ"),
    "partial_division": ("Divided only some of the terms by the number", "संख्या से केवल कुछ पदों को भाग दिया"),
    "cross_multiplication": ("Cross-multiplied the wrong pairs", "तिरछा गुणा गलत जोड़ियों में"),
    "divide_by_variable": ("Divided by an expression that can be zero (lost a solution)", "शून्य हो सकने वाले व्यंजक से भाग (एक हल खो गया)"),
    "missing_plus_minus": ("Forgot the negative square root (±)", "ऋणात्मक वर्गमूल (±) भूल गए"),
    "lost_solution": ("A solution was dropped", "एक हल छूट गया"),
    "gained_solution": ("An extra (false) solution appeared", "एक अतिरिक्त (गलत) हल आ गया"),
    "domain_violation": ("Answer makes a denominator zero", "उत्तर से हर शून्य हो जाता है"),
    "invalid_step": ("Step does not follow (unclassified)", "चरण मान्य नहीं (अवर्गीकृत)"),
}

RULES: dict[str, tuple[str, str]] = {
    "transposition_sign": ("when a term crosses '=', its sign flips", "जब पद '=' पार करता है, उसका चिह्न बदल जाता है"),
    "sign_slip": ("a sign only changes for a reason", "चिह्न किसी कारण से ही बदलता है"),
    "negative_distribution": ("a minus in front of a bracket changes the sign of every term inside",
                              "कोष्ठक के आगे का ऋण अंदर के हर पद का चिह्न बदलता है"),
    "distribution_first_term_only": ("the number outside multiplies every term inside", "बाहर की संख्या अंदर के हर पद से गुणा होती है"),
    "square_of_sum": ("(a + b)² = a² + 2ab + b²", "(a + b)² = a² + 2ab + b²"),
    "fraction_addition": ("make the denominators equal before adding", "जोड़ने से पहले हर बराबर कीजिए"),
    "exponent_product": ("same base: multiply powers → add exponents", "समान आधार: घातों का गुणा → घातांक जोड़ें"),
    "power_of_power": ("power of a power → multiply exponents", "घात की घात → घातांक गुणा करें"),
    "one_side_only": ("whatever you do to one side, do to the other", "जो एक पक्ष पर करें, वही दूसरे पर करें"),
    "inverse_operation": ("do the same operation to both sides", "दोनों पक्षों पर एक ही क्रिया करें"),
    "partial_division": ("dividing a side by a number divides every term on it", "किसी पक्ष को भाग देने पर उसके हर पद को भाग देते हैं"),
    "cross_multiplication": ("each numerator multiplies the other side's denominator", "हर अंश दूसरी ओर के हर से गुणा होता है"),
    "divide_by_variable": ("don't divide by something that can be 0 — factorise", "जो 0 हो सकता है उससे भाग न दें — गुणनखंड करें"),
    "missing_plus_minus": ("a square root has a + and a − answer", "वर्गमूल के + और − दो उत्तर होते हैं"),
    "lost_solution": ("if A × B = 0, check A = 0 and B = 0", "अगर A × B = 0, तो A = 0 और B = 0 दोनों जाँचें"),
    "domain_violation": ("reject answers that make a denominator 0", "जो उत्तर हर को 0 बनाए, उसे अस्वीकार करें"),
}

CONFUSION_WORDS = re.compile(
    r"confus|don'?t (understand|get)|no idea|not sure|lost|samajh|samjh|samjha|nahi pata|"
    r"समझ नहीं|पता नहीं|उलझ", re.IGNORECASE)


def label(error_type: str, lang: str) -> str:
    en, hi = ERROR_LABELS.get(error_type, ERROR_LABELS["invalid_step"])
    return tr(lang, en, hi)


@dataclass
class Stats:
    max_level: int = 0
    probes_right: int = 0
    probes_wrong: int = 0
    wrong_rewrites: int = 0
    same_error_repeats: int = 0
    confusion_signals: int = 0
    level_at_fix: int | None = None
    check_attempts: int = 0


@dataclass
class Session:
    id: str
    lang: str
    source: str  # "demo" | "ai" | "typed"
    question: str
    task: str
    lines: list[dict[str, Any]]
    diagnosis: Diagnosis
    phase: str = "TUTORING"
    level: int = 0
    error: ErrorFinding | None = None
    ref_line: int = 0  # number of the last valid line before the error
    ref_text: str = ""  # its text (what a rewrite is checked against)
    wrong_line: int = 0
    pending: Probe | None = None
    check: Check | None = None
    turns: list[dict[str, Any]] = field(default_factory=list)
    stats: Stats = field(default_factory=Stats)
    strategy_log: list[str] = field(default_factory=list)
    fixed: dict[int, str] = field(default_factory=dict)
    continued: list[str] = field(default_factory=list)  # valid lines written after the fix
    verified: bool | None = None
    created: float = field(default_factory=time.time)
    demo_id: str = ""
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    # ------------------------------------------------------------------ utils
    @property
    def var(self) -> str | None:
        return self.diagnosis.variable

    @property
    def mode(self) -> str:
        return self.diagnosis.mode

    def _seed(self) -> int:
        return int(hashlib.sha256((self.demo_id or self.id).encode()).hexdigest()[:8], 16)

    def _ctx(self) -> dict[str, Any]:
        return {"k": self.wrong_line, "p": self.ref_line, "var": self.var or "x", "lang": self.lang}

    def _say(self, text: str, kind: str = "message", **extra: Any) -> dict[str, Any]:
        turn = {"role": "tutor", "kind": kind, "text": text, **extra}
        self.turns.append(turn)
        return turn

    def _student(self, text: str) -> None:
        self.turns.append({"role": "student", "kind": "message", "text": text})

    def _t(self, en: str, hi: str) -> str:
        return tr(self.lang, en, hi)

    # --------------------------------------------------------------- hinting
    def _give_hint(self, prefix: str = "") -> None:
        assert self.error is not None
        if self.level >= MAX_LEVEL:
            self._show_step(prefix)
            return
        hint: Hint = build_hint(self.error.type, self.error.evidence, self.level, self._ctx())
        self.level = hint.level  # ladders may be shorter than 4
        self.stats.max_level = max(self.stats.max_level, self.level)
        self.pending = hint.probe
        self.strategy_log.append(f"L{self.level}:{hint.strategy}")
        text = (prefix + " " if prefix else "") + hint.text
        if hint.probe is None:
            text += " " + self._t("Then rewrite the line.", "फिर पंक्ति दोबारा लिखिए।")
        self._say(text, "hint", level=self.level, strategy=hint.strategy,
                  probe=hint.probe.public() if hint.probe else None,
                  visual=hint.visual, line=self.wrong_line)

    def _show_step(self, prefix: str = "") -> None:
        """Level 5: show only the corrected step, then ask the student to continue."""
        assert self.error is not None
        self.level = MAX_LEVEL
        self.stats.max_level = MAX_LEVEL
        self.pending = None
        self.strategy_log.append("L5:show_step")
        fixed = self.error.evidence.get("fixed_tex")
        k = line_name(self.wrong_line, self.lang) if self.wrong_line > 0 else self._t("the next line", "अगली पंक्ति")
        if fixed and _reveals_answer(fixed):
            # On one-step problems the corrected line IS the final answer — never show it.
            fixed = None
            body = self._t(
                f"I won't write the answer for you, but here is the exact move. Start again from "
                f"{line_name(self.ref_line, self.lang)} and do **the same operation to both sides**, one side at a time. "
                f"Fill in this box: ${self.error.evidence.get('blank_tex', '')}$",
                f"मैं उत्तर नहीं लिखूँगा, पर सही चाल बताता हूँ। {line_name(self.ref_line, self.lang)} से दोबारा शुरू कीजिए और "
                f"**दोनों पक्षों पर एक ही क्रिया** कीजिए। यह डिब्बा भरिए: ${self.error.evidence.get('blank_tex', '')}$")
            self._say((prefix + " " if prefix else "") + body, "hint", level=MAX_LEVEL, strategy="show_step",
                      line=self.wrong_line)
            return
        if fixed:
            body = self._t(
                f"Let me show you just this one step. {k.capitalize()} should be: $${fixed}$$ "
                "Compare it with what you wrote — spot the difference? Now **you** take it from here: "
                "write the next line (or your final answer).",
                f"मैं केवल यह एक चरण दिखाता हूँ। {k} ऐसी होनी चाहिए: $${fixed}$$ "
                "इसे अपनी पंक्ति से मिलाइए — अंतर दिखा? अब यहाँ से **आप** आगे बढ़िए: अगली पंक्ति (या अंतिम उत्तर) लिखिए।")
        else:
            body = self._t(
                f"Let's restart this step from {line_name(self.ref_line, self.lang)} and go one small move at a time. "
                "Write just the very next line.",
                f"इस चरण को {line_name(self.ref_line, self.lang)} से दोबारा शुरू करते हैं, एक-एक छोटा कदम। केवल अगली पंक्ति लिखिए।")
        self._say((prefix + " " if prefix else "") + body, "hint", level=MAX_LEVEL, strategy="show_step",
                  line=self.wrong_line)

    def _escalate(self, prefix: str, to_concept: bool = False) -> None:
        if self.level >= MAX_LEVEL:
            self._handoff()
            return
        self.level = max(self.level + 1, 3) if to_concept and self.level < 3 else self.level + 1
        self._give_hint(prefix)

    def _handoff(self) -> None:
        assert self.error is not None
        self.phase = "HANDOFF"
        self.pending = None
        self.verified = False
        self.strategy_log.append("handoff")
        self._say(self._t(
            "We've tried this from several angles and it's still not clicking — that's completely okay, and I'd "
            "rather not just hand you the answer. This is worth five minutes with your teacher. "
            f"Tell them: *\"I keep getting stuck on: {label(self.error.type, 'en')}.\"* "
            "You can also press **Try again** to have another go with a fresh explanation.",
            "हमने इसे कई तरह से समझने की कोशिश की, पर अभी बात बैठ नहीं रही — यह बिल्कुल ठीक है, और मैं सीधे उत्तर "
            "नहीं देना चाहता। इसे अपने शिक्षक के साथ पाँच मिनट देखना अच्छा रहेगा। "
            f"उनसे कहिए: *\"मैं यहाँ अटक रहा/रही हूँ: {label(self.error.type, 'hi')}।\"* "
            "आप **फिर से कोशिश** दबाकर नई व्याख्या के साथ दोबारा प्रयास भी कर सकते हैं।"), "handoff")

    # ------------------------------------------------------------------ start
    def start(self) -> None:
        d = self.diagnosis
        if d.final_status == "unsupported":
            self.phase = "DONE"
            self._say(d.unsupported_reason, "info")
            return
        if d.first_error is not None:
            self.error = d.first_error
            self.wrong_line = d.first_error.line
            self.ref_line = int(d.first_error.evidence.get("prev_line", 0))
            self.ref_text = self._line_text(self.ref_line)
            valid_before = [s for s in d.steps if s.status == "valid"]
            opening = []
            if valid_before:
                opening.append(self._t(
                    f"I've gone through your work line by line. Everything up to {line_name(self.ref_line, self.lang)} is correct — good start.",
                    f"मैंने आपका हल पंक्ति-दर-पंक्ति देखा। {line_name(self.ref_line, self.lang)} तक सब सही है — अच्छी शुरुआत।"))
            else:
                opening.append(self._t("I've gone through your work line by line.", "मैंने आपका हल पंक्ति-दर-पंक्ति देखा।"))
            opening.append(self._t(
                f"Your thinking slips at **{line_name(self.wrong_line, self.lang)}** — I've circled it.",
                f"आपकी सोच **{line_name(self.wrong_line, self.lang)}** पर फिसली है — मैंने उसे घेर दिया है।"))
            if any(s.status == "carried_forward" for s in d.steps):
                opening.append(self._t(
                    "The lines after it follow correctly from it, so fixing this one line fixes the rest.",
                    "इसके बाद की पंक्तियाँ इसी से सही ढंग से निकली हैं, इसलिए यह एक पंक्ति ठीक करने से बाकी ठीक हो जाएगा।"))
            if d.final_status == "right_answer_wrong_working":
                opening.append(self._t(
                    "Your final answer happens to be right, but the working that leads to it isn't — "
                    "in an exam the method earns the marks, so let's repair it.",
                    "आपका अंतिम उत्तर संयोग से सही है, पर उस तक पहुँचने का तरीका सही नहीं — "
                    "परीक्षा में अंक तरीके के मिलते हैं, तो चलिए उसे ठीक करते हैं।"))
            if d.other_errors:
                opening.append(self._t("There's one more slip later, but let's fix the first one first.",
                                       "आगे एक और गलती है, पर पहले पहली वाली ठीक करते हैं।"))
            if self.error.category == "careless":
                opening.append(self._t("It looks like a small slip, not a big misunderstanding.",
                                       "यह छोटी सी चूक लगती है, कोई बड़ी गलतफ़हमी नहीं।"))
            if self.error.confidence == "low":
                opening.append(self._t(
                    "⚠️ That line was hard to read, so I might have misread it — if so, press **Edit my work**.",
                    "⚠️ वह पंक्ति पढ़ना कठिन था, हो सकता है मैंने गलत पढ़ा हो — तो **मेरा हल बदलें** दबाइए।"))
            self._say(" ".join(opening), "diagnosis", line=self.wrong_line)
            self.level = 1
            self._give_hint()
            return
        if d.final_status == "correct":
            self.stats.level_at_fix = 0
            self._say(self._t(
                "I checked every line: each step is valid and your final answer is right. Well done! 🎉",
                "मैंने हर पंक्ति जाँची: हर चरण मान्य है और आपका अंतिम उत्तर सही है। बहुत बढ़िया! 🎉"), "praise")
            self._enter_check()
            return
        # incomplete or unverified: continue from the last good line
        last = [s for s in d.steps if s.status in ("valid", "given")]
        self.ref_line = last[-1].index if last else 0
        self.ref_text = self._line_text(self.ref_line)
        self.phase = "FINISHING"
        self._say(self._t(
            f"Every step you wrote is correct so far — you stopped at {line_name(self.ref_line, self.lang)}. "
            "What's the next line?",
            f"आपके लिखे सभी चरण अभी तक सही हैं — आप {line_name(self.ref_line, self.lang)} पर रुके। अगली पंक्ति क्या होगी?"),
            "prompt")

    def _line_text(self, n: int) -> str:
        if n == 0:
            return self.question
        return str(self.lines[n - 1]["text"])

    # ----------------------------------------------------------------- events
    def handle(self, event: dict[str, Any]) -> None:
        etype = event.get("type", "")
        if event.get("lang") in ("en", "hi"):
            self.lang = event["lang"]
        text = str(event.get("text", "") or "").strip()
        option = event.get("option")
        if etype in ("probe_answer", "line", "check_answer", "explain") and text:
            self._student(text)
        elif option is not None and etype in ("probe_answer", "check_answer"):
            opts = (self.pending.options if self.pending else (self.check.options if self.check else []))
            if isinstance(option, int) and 0 <= option < len(opts):
                self._student(opts[option])
        elif etype in ("hint", "simpler", "confused", "retry"):
            self._student({"hint": self._t("Another hint, please", "एक और संकेत दीजिए"),
                           "simpler": self._t("Can you explain it more simply?", "थोड़ा और आसान करके समझाइए?"),
                           "confused": self._t("I'm still confused", "मुझे अभी भी समझ नहीं आया"),
                           "retry": self._t("Let me try again", "मुझे फिर से कोशिश करने दीजिए")}[etype])

        if self.phase == "DONE":
            self._say(self._t("This session is finished. Start a new one any time!", "यह सत्र पूरा हो गया। कभी भी नया शुरू कीजिए!"), "info")
            return
        if self.phase == "HANDOFF":
            if etype == "retry":
                self.phase = "TUTORING"
                self.level = 2
                self._escalate(self._t("Okay — fresh start, different angle.", "ठीक है — नई शुरुआत, नया तरीका।"), True)
            else:
                self._say(self._t("Press **Try again** when you're ready for another go.",
                                  "जब तैयार हों तो **फिर से कोशिश** दबाइए।"), "info")
            return

        if self.phase == "CHECK":
            self._on_check_answer(text, option)
            return

        if etype in ("hint", "simpler", "confused"):
            if etype == "confused":
                self.stats.confusion_signals += 1
            if self.phase == "FINISHING" and self.error is None:
                self._say(self._t(
                    "Look at your last correct line. What single operation would bring the unknown closer to being alone? "
                    "Do that to both sides and write the new line.",
                    "अपनी आख़िरी सही पंक्ति देखिए। कौन सी एक क्रिया अज्ञात को अकेला करने के और पास ले जाएगी? "
                    "उसे दोनों पक्षों पर कीजिए और नई पंक्ति लिखिए।"), "hint", level=1, strategy="next_step")
                return
            prefix = {
                "hint": "",
                "simpler": self._t("Let's make it simpler.", "चलिए इसे आसान करते हैं।"),
                "confused": self._t("No problem — let's try a completely different way.", "कोई बात नहीं — बिल्कुल अलग तरीके से समझते हैं।"),
            }[etype]
            self._escalate(prefix, to_concept=etype in ("simpler", "confused"))
            return

        if etype == "explain" or (etype in ("probe_answer", "line") and text and CONFUSION_WORDS.search(text)
                                  and not _looks_like_math(text)):
            if CONFUSION_WORDS.search(text):
                self.stats.confusion_signals += 1
                self._escalate(self._t("Thanks for telling me. Let's look at it differently.",
                                       "बताने के लिए धन्यवाद। इसे दूसरे तरीके से देखते हैं।"), to_concept=True)
                return
            self._say(self._t(
                "Thanks for explaining your thinking. I check maths exactly, so show me in maths: rewrite the line.",
                "अपनी सोच बताने के लिए धन्यवाद। मैं गणित सटीक रूप से जाँचता हूँ, तो गणित में दिखाइए: पंक्ति दोबारा लिखिए।"), "prompt")
            return

        if etype == "probe_answer":
            self._on_probe(text, option)
            return
        if etype == "line":
            self._on_line(text)
            return
        self._say(self._t("I didn't understand that action.", "मैं यह क्रिया नहीं समझ पाया।"), "info")

    # ------------------------------------------------------------ handlers
    def _is_line_attempt_during_probe(self, text: str) -> bool:
        """True when a student typing to a math probe clearly submitted a step rewrite instead of a scalar."""
        if self.pending is None or self.pending.kind == "choice" or not text:
            return False
        cleaned = normalise(text)
        if self.mode == "solve" and "=" in cleaned:
            try:
                parsed = parse_line(text)
            except ParseError:
                # Malformed equation (e.g. "3x + = 15" or "x == 3"): route to _on_line for line-parse feedback.
                return True
            if parsed.kind == "roots":
                return True
            if parsed.kind == "equation":
                # A bare single-variable assignment like "x = 5" could be a wrong scalar probe answer,
                # so only treat it as a line rewrite when it is genuinely a valid next step (e.g. "x = 3").
                if isinstance(parsed.lhs, sp.Symbol) and parsed.rhs is not None and not parsed.rhs.free_symbols:
                    ok, _, problem = check_replacement(self.ref_text, text, self.mode, self.var)
                    return not problem and ok and not _same_line(self.ref_text, text)
                return True
        if self.mode == "simplify":
            ok, _, problem = check_replacement(self.ref_text, text, self.mode, self.var)
            return not problem and ok and not _same_line(self.ref_text, text)
        return False

    def _on_probe(self, text: str, option: Any) -> None:
        if self.pending is None:
            # no open question: treat it as a line rewrite
            self._on_line(text)
            return
        probe = self.pending
        ok: bool | None
        if probe.kind == "choice":
            ok = option == probe.correct_option if option is not None else None
        else:
            ok = _math_matches(text, probe.expected)
            if ok is not True and self._is_line_attempt_during_probe(text):
                self._on_line(text)
                return
        if ok is None:
            self._say(self._t(
                "I couldn't read that as a number or expression. Try something like `7`, `-7` or `x - 5`.",
                "मैं इसे संख्या या व्यंजक के रूप में नहीं पढ़ पाया। `7`, `-7` या `x - 5` जैसा लिखकर देखिए।"), "info")
            return
        if ok:
            self.stats.probes_right += 1
            self.pending = None
            k = line_name(self.wrong_line, self.lang) if self.wrong_line > 0 else self._t("your line", "अपनी पंक्ति")
            self._say(self._t(f"Yes, exactly. ✓ Now use that to rewrite **{k}**.",
                              f"हाँ, बिल्कुल। ✓ अब इसकी मदद से **{k}** दोबारा लिखिए।"), "praise", ask="line")
            return
        self.stats.probes_wrong += 1
        self._escalate(self._t("Not quite — let's look at it another way.", "पूरी तरह नहीं — इसे दूसरे तरीके से देखते हैं।"))

    def _on_line(self, text: str) -> None:
        if not text:
            return
        if self.phase == "FINISHING":
            self._on_finishing_line(text)
            return
        assert self.error is not None
        ok, finding, problem = check_replacement(self.ref_text, text, self.mode, self.var)
        if problem:
            self._say(self._t(f"I couldn't read that line as maths ({problem}). Try writing it like `2x = 16`.",
                              f"मैं वह पंक्ति गणित के रूप में नहीं पढ़ पाया ({problem})। `2x = 16` जैसे लिखिए।"), "info")
            return
        if ok:
            if _same_line(self.ref_text, text):
                self._say(self._t(f"That's the same as {line_name(self.ref_line, self.lang)} — now do the step.",
                                  f"यह तो {line_name(self.ref_line, self.lang)} जैसा ही है — अब चरण कीजिए।"), "prompt")
                return
            if self.wrong_line > 0:
                self.fixed[self.wrong_line] = text
            else:
                self.continued.append(text)
            self.pending = None
            if self.stats.level_at_fix is None:
                self.stats.level_at_fix = self.level
            self.strategy_log.append("fixed")
            self._accept_good_line(text, fixed_error=True)
            return
        assert finding is not None
        self.stats.wrong_rewrites += 1
        if finding.type == self.error.type and finding.type != "invalid_step":
            self.stats.same_error_repeats += 1
            # a "careless" slip made twice is treated as a misconception
            finding.category = "conceptual (repeated)" if self.error.category.startswith(("careless", "conceptual (")) \
                else self.error.category
            finding.line = self.wrong_line
            finding.evidence.setdefault("prev_line", str(self.ref_line))
            self.error = finding
            self._escalate(self._t("Hmm — that's the same slip again, so let's tackle the idea behind it.",
                                   "हम्म — यह फिर वही चूक है, तो इसके पीछे का विचार समझते हैं।"), to_concept=True)
            return
        if finding.type != "invalid_step":
            finding.line = self.wrong_line
            finding.evidence.setdefault("prev_line", str(self.ref_line))
            self.error = finding
            self.level = 1
            self._give_hint(self._t("Closer! The first issue is fixed, but there's a different slip now.",
                                    "पास पहुँच गए! पहली गलती ठीक हुई, पर अब एक अलग चूक है।"))
            return
        self._escalate(self._t("Not yet — that line still doesn't follow.", "अभी नहीं — वह पंक्ति अभी भी मान्य नहीं।"))

    def _accept_good_line(self, text: str, fixed_error: bool) -> None:
        var_sym = sp.Symbol(self.var, real=True) if self.var else None
        final = False
        try:
            line = parse_line(text)
            final = is_solved_form(line, var_sym) if self.mode == "solve" else _is_simplified(line, self.question)
        except ParseError:
            final = False
        self.ref_text = text
        self.ref_line = -2  # "your previous line"
        if not fixed_error:
            self.continued.append(text)
        if final:
            if fixed_error:
                msg = self._t("✓ That's right — and that's your correct final answer. You found it yourself!",
                              "✓ बिल्कुल सही — और यही आपका सही अंतिम उत्तर है। आपने खुद ढूँढा!")
            else:
                msg = self._t("✓ Correct final answer!", "✓ सही अंतिम उत्तर!")
            self._say(msg, "praise", fixed_line=self.wrong_line if fixed_error else None, fixed_text=text)
            self._enter_check()
            return
        self.phase = "FINISHING"
        self.error = None
        if fixed_error:
            msg = self._t("✓ That line is correct now. Carry on from it — what's the next line?",
                          "✓ अब वह पंक्ति सही है। उससे आगे बढ़िए — अगली पंक्ति क्या होगी?")
        else:
            msg = self._t("✓ Valid step. Keep going.", "✓ मान्य चरण। आगे बढ़िए।")
        self._say(msg, "praise", fixed_line=self.wrong_line if fixed_error else None, fixed_text=text)

    def _on_finishing_line(self, text: str) -> None:
        ok, finding, problem = check_replacement(self.ref_text, text, self.mode, self.var)
        if problem:
            self._say(self._t(f"I couldn't read that line as maths ({problem}).",
                              f"मैं वह पंक्ति गणित के रूप में नहीं पढ़ पाया ({problem})।"), "info")
            return
        if ok:
            self._accept_good_line(text, fixed_error=False)
            return
        assert finding is not None
        self.stats.wrong_rewrites += 1
        finding.line = -1
        finding.evidence["prev_line"] = "-2"
        self.error = finding
        self.wrong_line = -1
        self.phase = "TUTORING"
        self.level = 1
        self._give_hint(self._t("Careful — this new line has a slip.", "ध्यान दीजिए — इस नई पंक्ति में एक चूक है।"))

    # ---------------------------------------------------------------- check
    def _enter_check(self) -> None:
        self.phase = "CHECK"
        self.pending = None
        etype = (self.diagnosis.first_error.type if self.diagnosis.first_error else "transposition_sign")
        quick = (self.stats.level_at_fix or 0) <= 2 and self.stats.wrong_rewrites == 0 and self.stats.probes_wrong == 0
        difficulty = "transfer" if quick else "near"
        self.check = make_check(etype, difficulty, self.lang, self._seed())
        self.strategy_log.append(f"check:{difficulty}")
        if quick:
            intro = self._t("Quick check to make sure it sticks — a slightly different one:",
                            "पक्का करने के लिए एक छोटा सवाल — थोड़ा अलग:")
        else:
            rule = RULES.get(etype)
            reminder = f" {self._t('Remember', 'याद रखिए')}: *{tr(self.lang, *rule)}*." if rule else ""
            intro = self._t("You got there! Let's make sure the idea is solid with one similar question.",
                            "आप पहुँच गए! एक मिलते-जुलते सवाल से पक्का करते हैं कि बात समझ आ गई।") + reminder
        self._say(intro + " " + self.check.prompt, "check", check=self.check.public())

    def _on_check_answer(self, text: str, option: Any) -> None:
        assert self.check is not None
        verdict, detail = grade(self.check, text or None, option if isinstance(option, int) else None)
        if verdict == "unreadable":
            self._say(self._t("I couldn't read that answer. Try something like `y = 4` or `2y + 6`.",
                              "मैं वह उत्तर नहीं पढ़ पाया। `y = 4` या `2y + 6` जैसा लिखिए।"), "info")
            return
        if verdict == "form":
            what = self._t("fully expanded (no brackets)", "पूरी तरह विस्तारित (बिना कोष्ठक)") if detail == "expanded" \
                else self._t("a single number", "एक संख्या")
            self._say(self._t(f"That's equal, but please write it {what}.", f"यह बराबर है, पर कृपया इसे {what} लिखिए।"), "info")
            return
        self.stats.check_attempts += 1
        if verdict == "correct":
            self.verified = True
            self.phase = "DONE"
            self.strategy_log.append("verified")
            self._say(self._t("✓ Correct! You've shown you understand it, not just fixed it once.",
                              "✓ सही! आपने दिखा दिया कि आप इसे समझ गए हैं, सिर्फ़ एक बार ठीक नहीं किया।"), "praise")
            self._summary()
            return
        if self.stats.check_attempts >= 2:
            self.verified = False
            self.phase = "DONE"
            self.strategy_log.append("not_verified")
            self._say(self._t(
                "Not quite. I'll be honest: you fixed your own line, but this idea isn't secure yet. "
                "A few more practice questions on it — or a quick chat with your teacher — will help.",
                "पूरी तरह नहीं। सच कहूँ तो: आपने अपनी पंक्ति ठीक की, पर यह विचार अभी पक्का नहीं हुआ। "
                "इस पर कुछ और अभ्यास — या शिक्षक से छोटी सी बात — मदद करेगी।"), "info")
            self._summary()
            return
        if verdict == "trap":
            self._say(self._t(f"Hmm. {detail} Try once more.", f"हम्म। {detail} एक बार और कोशिश कीजिए।"), "hint",
                      strategy="check_trap")
        else:
            self._say(self._t("Not quite — check each step once more and try again.",
                              "पूरी तरह नहीं — हर चरण एक बार फिर जाँचिए और दोबारा कोशिश कीजिए।"), "hint",
                      strategy="check_retry")

    def _summary(self) -> None:
        s = self.stats
        etype = self.diagnosis.first_error.type if self.diagnosis.first_error else None
        if etype is None:
            profile = "correct_first_time"
        elif (s.level_at_fix or 0) <= 2 and s.wrong_rewrites == 0:
            profile = "quick"
        elif (s.level_at_fix or 0) >= 4 or s.confusion_signals or s.wrong_rewrites >= 2:
            profile = "needed_support"
        else:
            profile = "steady"
        self._say("", "summary", summary={
            "verified": self.verified,
            "error": label(etype, self.lang) if etype else None,
            "rule": tr(self.lang, *RULES[etype]) if etype and etype in RULES else None,
            "hint_levels_used": s.level_at_fix if s.level_at_fix is not None else s.max_level,
            "wrong_rewrites": s.wrong_rewrites,
            "confusion_signals": s.confusion_signals,
            "profile": profile,
        })

    # ----------------------------------------------------------------- views
    def public(self) -> dict[str, Any]:
        d = self.diagnosis
        finished = self.phase in ("DONE", "HANDOFF")
        return {
            "id": self.id,
            "lang": self.lang,
            "source": self.source,
            "phase": self.phase,
            "level": self.level,
            "strategy": STRATEGY_NAMES.get(self.level, ""),
            "question": self.question,
            "lines": self.lines,
            "fixed": {str(k): v for k, v in self.fixed.items()},
            "continued": self.continued,
            "wrong_line": self.wrong_line,
            "awaiting": ("check" if self.phase == "CHECK" else
                         "probe" if self.pending is not None else
                         "line" if self.phase in ("TUTORING", "FINISHING") else "none"),
            "probe": self.pending.public() if self.pending else None,
            "check": self.check.public() if (self.check and self.phase == "CHECK") else None,
            "turns": self.turns,
            "verified": self.verified,
            "teacher": {
                "mode": d.mode,
                "variable": d.variable,
                # Answer-revealing details are withheld until the lesson ends, so the
                # teacher view can't be used to skip the thinking.
                "answers_hidden": not finished,
                "true_answer": d.true_answer if finished else None,
                "final_status": d.final_status if finished else None,
                "steps": [{**asdict(st), "solutions": st.solutions if finished else ""} for st in d.steps],
                "first_error": ({**asdict(d.first_error), "label": label(d.first_error.type, "en"),
                                 "evidence": d.first_error.evidence if finished
                                 else _safe_evidence(d.first_error.evidence)}
                                if d.first_error else None),
                "current_error": ({"type": self.error.type, "category": self.error.category,
                                   "label": label(self.error.type, "en"), "confidence": self.error.confidence}
                                  if self.error else None),
                "other_errors": d.other_errors,
                "warnings": d.warnings,
                "stats": asdict(self.stats),
                "strategy_log": self.strategy_log,
            },
        }


# ---------------------------------------------------------------------------
# helpers


# Evidence keys that describe the student's own mistake without revealing the fix.
_SAFE_EVIDENCE = {"term", "side", "from_side", "bracket", "factor", "first", "last", "divisor", "square",
                  "a", "b", "c", "d", "f1", "f2", "wrong", "op", "amount", "untouched", "lhs", "rhs",
                  "denominator", "base", "m", "n", "prev_line", "count_prev", "count_curr", "kept"}


def _safe_evidence(ev: dict[str, str]) -> dict[str, str]:
    return {k: v for k, v in ev.items() if k in _SAFE_EVIDENCE}


def _reveals_answer(fixed_tex: str) -> bool:
    """True if a corrected line like 'x = 12' or 'x = \\pm 7' is already the final answer."""
    plain = re.sub(r"\\(pm|frac|sqrt|left|right|cdot|;|,)", "", fixed_tex)
    return bool(re.fullmatch(r"\s*[A-Za-z]\s*=\s*[^A-Za-z]*", plain))


def _looks_like_math(text: str) -> bool:
    return bool(re.search(r"[0-9=+\-*/^()]", text)) and len(re.findall(r"[A-Za-z]{3,}", text)) == 0


def _math_matches(text: str, expected: str) -> bool | None:
    try:
        got = parse_answer(text)
    except ParseError:
        return None
    exp = sp.sympify(expected, locals={c: sp.Symbol(c, real=True) for c in "abcdefghijklmnopqrstuvwxyz"})
    if isinstance(exp, (list, tuple)):
        got_list = got if isinstance(got, list) else [got]
        return {sp.nsimplify(g) for g in got_list} == {sp.nsimplify(e) for e in exp}
    if isinstance(got, list):
        if len(got) != 1:
            return False
        got = got[0]
    return bool(sp.simplify(got - exp) == 0)


def _same_line(a: str, b: str) -> bool:
    return normalise(a).replace(" ", "") == normalise(b).replace(" ", "")


def _is_simplified(line: Any, question: str) -> bool:
    """For simplify-mode: accept as final if it is fully expanded / a number."""
    if line.expr is None:
        return False
    value = evaluate(line.expr)
    return bool(value.is_number or sp.expand(value) == value)


# ---------------------------------------------------------------------------
# session store (in memory - fine for a single-instance prototype)

_SESSIONS: dict[str, Session] = {}
_MAX_SESSIONS = 500
SESSION_TTL_SECONDS = 3 * 60 * 60  # sessions (and the maths lines in them) are forgotten after 3 hours
_LOCK = threading.Lock()


def _evict_expired(now: float) -> None:
    for sid in [k for k, v in _SESSIONS.items() if now - v.created > SESSION_TTL_SECONDS]:
        _SESSIONS.pop(sid, None)


def create_session(question: str, task: str, lines: list[dict[str, Any]], lang: str, source: str,
                   demo_id: str = "") -> Session:
    inputs = [LineInput(str(li.get("text", "")), float(li.get("confidence", 1.0)), bool(li.get("crossed_out", False)))
              for li in lines]
    diagnosis = diagnose(question, task, inputs)
    # 128-bit random id: knowing one session id tells you nothing about another.
    s = Session(uuid.uuid4().hex, lang if lang in ("en", "hi") else "en", source, question, task,
                lines, diagnosis, demo_id=demo_id)
    s.start()
    with _LOCK:
        now = time.time()
        _evict_expired(now)
        if len(_SESSIONS) >= _MAX_SESSIONS:
            oldest = min(_SESSIONS.values(), key=lambda x: x.created)
            _SESSIONS.pop(oldest.id, None)
        _SESSIONS[s.id] = s
    return s


def get_session(session_id: str) -> Session | None:
    with _LOCK:
        s = _SESSIONS.get(session_id)
        if s is not None and time.time() - s.created > SESSION_TTL_SECONDS:
            _SESSIONS.pop(session_id, None)
            return None
        return s
