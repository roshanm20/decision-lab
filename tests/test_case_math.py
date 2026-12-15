from types import SimpleNamespace

import pytest

from decisionlab.cli import main
from decisionlab.consulting import case_math


def test_mixed_drill_answers_match_hand_calculations():
    drills = case_math.make_drills(seed=19, count=4, topic="mixed")

    # Half of 196 is 98. The drop of 780 is one fifth of 3,900.
    assert "1,960 orders" in drills[0].question
    assert drills[0].answer.startswith("98 orders.")
    assert "3,900 to 3,120" in drills[1].question
    assert drills[1].answer.startswith("-20%.")

    # 220 units at a 50 rupee margin cover 11,000 exactly.
    # One quarter of 75,000 times four is 75,000 packs each month.
    assert "INR 11,000" in drills[2].question
    assert drills[2].answer.startswith("220 units per month.")
    assert "75,000 households" in drills[3].question
    assert drills[3].answer.startswith("900,000 packs per year.")


def test_break_even_rounds_up_if_previous_unit_would_lose_money():
    drill = case_math.make_drills(seed=5, count=1, topic="break-even")[0]
    assert "INR 12,500" in drill.question
    assert "INR 135 per unit" in drill.question and "INR 60 per unit" in drill.question
    # 166 units contribute 12,450. 167 contribute 12,525 and cover the fixed costs.
    assert drill.answer.startswith("167 units per month.")


def test_cli_hides_answers_and_prints_a_seed_that_repeats_the_set(capsys):
    flags = ["case-math", "--topic", "growth", "--count", "2", "--seconds-per-question", "15"]
    assert main(flags) == 0
    original = capsys.readouterr().out
    seed = original.splitlines()[0].split("|")[1].strip().removeprefix("seed ")
    assert original.count("year over year") == 2
    assert "Time target: 30 s (15 s per question)" in original
    assert "Worked answers" not in original

    assert main([*flags, "--seed", seed, "--answers"]) == 0
    replay = capsys.readouterr().out
    assert replay.startswith(original + "\nWorked answers\n")


def test_timed_mode_reports_elapsed_and_reveals_answers_after_enter(monkeypatch, capsys):
    times = iter((100.0, 117.5))
    monkeypatch.setattr(case_math, "time", SimpleNamespace(perf_counter=lambda: next(times)))

    def stop_timer(prompt):
        prior = capsys.readouterr().out
        assert "Questions (illustrative)" in prior
        assert "Worked answers" not in prior
        assert "Press Enter" in prompt
        return ""

    monkeypatch.setattr("builtins.input", stop_timer)
    assert main(["case-math", "--count", "1", "--seed", "19", "--timed"]) == 0
    out = capsys.readouterr().out
    assert "Elapsed: 17.5 s (target: 30 s)" in out
    assert "Worked answers\n1. 98 orders." in out


def test_timed_mode_explains_closed_input(monkeypatch, capsys):
    def closed_input(_prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", closed_input)
    assert main(["case-math", "--count", "1", "--timed"]) == 2
    assert "--timed needs input" in capsys.readouterr().err


@pytest.mark.parametrize("option", ["--count", "--seconds-per-question"])
def test_cli_rejects_nonpositive_values(option, capsys):
    assert main(["case-math", option, "0"]) == 2
    assert f"{option} must be at least 1" in capsys.readouterr().err
