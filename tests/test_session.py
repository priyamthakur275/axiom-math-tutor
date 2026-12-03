"""Tutoring state machine: the two required demonstrations and adaptive behaviour."""

from app.demo.scenarios import SCENARIOS, get_scenario
from app.tutor.session import create_session


def demo(sid, lang="en"):
    sc = get_scenario(sid)
    return create_session(sc["question"], sc["task"], sc["lines"], lang, "demo", sid)


def tutor_texts(s):
    return " ".join(t["text"] for t in s.turns if t["role"] == "tutor")


def test_scenario_a_quick_student_minimal_scaffolding():
    s = demo("riya-quick")
    assert s.wrong_line == 1 and s.error.type == "transposition_sign"
    for ev in get_scenario("riya-quick")["script"]:
        s.handle({k: v for k, v in ev.items() if k != "label"})
    assert s.phase == "DONE" and s.verified is True
    assert s.stats.level_at_fix == 1  # fixed after the first hint
    assert "check:transfer" in s.strategy_log  # quick learner gets the transfer question
    summary = [t for t in s.turns if t["kind"] == "summary"][0]["summary"]
    assert summary["profile"] == "quick"


def test_scenario_b_confused_student_gets_a_different_strategy():
    s = demo("arjun-confused")
    assert s.error.type == "divide_by_variable"
    for ev in get_scenario("arjun-confused")["script"]:
        s.handle({k: v for k, v in ev.items() if k != "label"})
    log = s.strategy_log
    # wrong answer -> probe, confusion -> new explanation (concept), not a repeated hint
    assert log[:3] == ["L1:point", "L2:probe", "L3:concept"]
    assert s.stats.confusion_signals == 1
    assert "check:near" in log  # struggling learner gets the near question with a rule reminder
    assert any(t.get("strategy") == "check_trap" for t in s.turns)  # trap recognised
    assert s.phase == "DONE" and s.verified is True
    summary = [t for t in s.turns if t["kind"] == "summary"][0]["summary"]
    assert summary["profile"] == "needed_support"


def test_hints_never_reveal_the_final_answer():
    for sid in ("riya-quick", "arjun-confused"):
        s = demo(sid)
        for _ in range(4):
            s.handle({"type": "hint"})
        text = tutor_texts(s)
        assert "x = 8" not in text and "x=8" not in text
        assert "x = 0 or x = 5" not in text


def test_wrong_correction_is_never_accepted():
    s = demo("riya-quick")
    s.handle({"type": "line", "text": "5x - 3x = 9 - 7"})  # same wrong line
    assert s.phase == "TUTORING" and not s.fixed
    s.handle({"type": "line", "text": "5x + 3x = 9 + 7"})  # a different wrong line
    assert not s.fixed


def test_repeated_same_error_jumps_to_concept_and_marks_misconception():
    s = demo("riya-quick")
    s.handle({"type": "line", "text": "5x - 3x = 9 - 7"})
    assert s.level == 3 and s.stats.same_error_repeats == 1
    assert s.error.category == "conceptual (repeated)"


def test_new_different_error_gets_its_own_hint():
    s = demo("riya-quick")
    s.handle({"type": "line", "text": "5x - 3x = 9 + 8"})
    assert s.error.type == "arithmetic_slip" and s.level == 1


def test_simpler_and_confused_switch_to_concept_level():
    s = demo("riya-quick")
    s.handle({"type": "simpler"})
    assert s.level == 3
    s2 = demo("riya-quick")
    s2.handle({"type": "line", "text": "I don't understand"})
    assert s2.level == 3 and s2.stats.confusion_signals == 1


def test_hint_escalation_is_bounded_and_hands_off():
    s = demo("riya-quick")
    for _ in range(10):
        s.handle({"type": "hint"})
    assert s.phase == "HANDOFF" and s.verified is False
    assert "L5:show_step" in s.strategy_log
    s.handle({"type": "retry"})
    assert s.phase == "TUTORING"


def test_probe_answers_checked_exactly():
    s = demo("riya-quick")
    s.handle({"type": "hint"})  # level 2: "what should -7 become?"
    assert s.pending.kind == "math"
    s.handle({"type": "probe_answer", "text": "-7"})
    assert s.stats.probes_wrong == 1
    s3 = demo("riya-quick")
    s3.handle({"type": "hint"})
    s3.handle({"type": "probe_answer", "text": "plus 7"})
    assert s3.stats.probes_right == 1


def test_correct_attempt_goes_straight_to_check():
    sc = get_scenario("riya-quick")
    s = create_session(sc["question"], "solve", [{"text": "5x - 3x = 9 + 7"}, {"text": "x = 8"}], "en", "typed")
    assert s.phase == "CHECK"


def test_failing_check_twice_is_reported_honestly():
    s = demo("riya-quick")
    s.handle({"type": "line", "text": "x = 8"})
    assert s.phase == "CHECK"
    s.handle({"type": "check_answer", "text": "y = 100"})
    s.handle({"type": "check_answer", "text": "y = 101"})
    assert s.phase == "DONE" and s.verified is False


def test_hindi_session():
    s = demo("arjun-confused", "hi")
    assert "पंक्ति" in tutor_texts(s)


def test_all_demo_scenarios_load():
    for sc in SCENARIOS:
        s = demo(sc["id"])
        assert s.diagnosis.first_error is not None


# -- QA hardening regressions: Issue 2 (student probe interaction) -------------


def _distribution_session(lang="en"):
    return create_session(
        "3(x + 2) = 15",
        "solve",
        [
            {"text": "3(x + 2) = 15"},
            {"text": "3x + 2 = 15"},
            {"text": "3x = 13"},
            {"text": "x = 13/3"},
        ],
        lang,
        "typed",
    )


def test_full_repaired_equation_accepted_when_math_probe_open():
    s = _distribution_session()
    s.handle({"type": "hint"})  # Level 2 scalar math probe: "So what is (3) × (2)?" (expected "6")
    assert s.phase == "TUTORING" and s.pending is not None and s.pending.kind == "math"

    # Frontend submits under active form kind "probe_answer", while student enters repaired equation.
    s.handle({"type": "probe_answer", "text": "3x + 6 = 15"})
    assert s.stats.probes_wrong == 0
    assert s.pending is None
    assert s.fixed == {2: "3x + 6 = 15"}
    assert s.phase == "FINISHING"
    assert s.verified is None  # must NOT prematurely award understanding
    assert s.public()["teacher"]["answers_hidden"] is True
    assert "x = 3" not in tutor_texts(s)

    # Student must still solve to x = 3 and pass the understanding check.
    s.handle({"type": "line", "text": "3x = 9"})
    s.handle({"type": "line", "text": "x = 3"})
    assert s.phase == "CHECK" and s.verified is None
    assert s.public()["teacher"]["answers_hidden"] is True

    # Fail check wrong answer does not mark verified
    s.handle({"type": "check_answer", "text": "5y + 9"})
    assert s.verified is None

    # Solve dynamic understanding check correctly to earn verified=True
    import re

    import sympy as sp
    m = re.findall(r"\$([^$]+)\$", s.check.prompt)[-1]
    expr = sp.expand(sp.sympify(re.sub(r"(\d)([A-Za-z(])", r"\1*\2", m), locals={"y": sp.Symbol("y", real=True)}))
    s.handle({"type": "check_answer", "text": str(expr).replace("*", "")})
    assert s.phase == "DONE" and s.verified is True
    assert s.public()["teacher"]["answers_hidden"] is False


def test_simplify_repaired_expression_accepted_during_math_probe():
    s = create_session("(x + 3)^2 - 2x", "simplify", [{"text": "x^2 + 9 - 2x"}], "en", "typed")
    s.handle({"type": "hint"})  # Level 2 numerical test_point math probe
    assert s.pending is not None and s.pending.kind == "math"
    s.handle({"type": "probe_answer", "text": "x^2 + 6x + 9 - 2x"})
    assert s.stats.probes_wrong == 0
    assert s.fixed == {1: "x^2 + 6x + 9 - 2x"}
    assert s.verified is None


def test_correct_scalar_probe_input_still_works():
    s = _distribution_session()
    s.handle({"type": "hint"})
    assert s.pending is not None and s.pending.kind == "math"
    s.handle({"type": "probe_answer", "text": "6"})
    assert s.stats.probes_right == 1 and s.stats.probes_wrong == 0
    assert s.pending is None and not s.fixed


def test_incorrect_scalar_probe_input_including_wrong_x_assignment_scores_wrong():
    s = _distribution_session()
    s.handle({"type": "hint"})
    s.handle({"type": "probe_answer", "text": "5"})
    assert s.stats.probes_wrong == 1 and s.level == 3

    s2 = _distribution_session()
    s2.handle({"type": "hint"})
    s2.handle({"type": "probe_answer", "text": "x = 5"})
    assert s2.stats.probes_wrong == 1 and not s2.fixed


def test_malformed_equations_during_math_probe_report_line_error_safely():
    for bad in ("3x + = 15", "x == 3", "3x + ? = 15"):
        s = _distribution_session()
        s.handle({"type": "hint"})
        s.handle({"type": "probe_answer", "text": bad})
        assert s.stats.probes_wrong == 0
        assert s.stats.wrong_rewrites == 0
        assert s.level == 2
        assert "couldn't read that line" in s.turns[-1]["text"]


def test_repeated_wrong_equation_and_handoff_progression_during_probe():
    s = _distribution_session()
    s.handle({"type": "hint"})  # Level 2 open probe
    s.handle({"type": "probe_answer", "text": "3x + 2 = 15"})  # repeats the exact distribution error
    assert s.stats.probes_wrong == 0
    assert s.stats.wrong_rewrites == 1 and s.stats.same_error_repeats == 1
    assert s.level == 3 and s.verified is None

    # Exhaust remaining levels cleanly -> bounded HANDOFF, never reveals x = 3
    s.handle({"type": "probe_answer", "option": 0})   # Level 3 choice wrong -> Level 4 scaffold (math probe)
    s.handle({"type": "probe_answer", "text": "0"})   # Level 4 scaffold wrong -> Level 5 show_step (line pending)
    s.handle({"type": "line", "text": "3x + 2 = 15"})  # Level 5 still wrong -> HANDOFF
    assert s.phase == "HANDOFF" and s.verified is False
    assert "x = 3" not in tutor_texts(s)
    s.handle({"type": "retry"})
    assert s.phase == "TUTORING"
