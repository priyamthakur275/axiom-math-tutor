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
