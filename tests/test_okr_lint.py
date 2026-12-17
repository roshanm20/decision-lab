from pathlib import Path

import pytest

from decisionlab.cli import main
from decisionlab.product.okr_lint import lint_result


@pytest.mark.parametrize("baseline, target", [("0", "5"), ("-2.5", "+3"), ("42%", "55%"), (".5", "0.9")])
def test_measured_results_accept_numeric_baselines_and_targets(baseline, target):
    assert lint_result("Better support", "Reduce median response time", baseline, target) == []


def test_number_in_a_task_deadline_is_not_a_numeric_measure():
    assert lint_result("Better support", "ROLL OUT the help centre in Q1", "", "") == [
        "Enter a numeric baseline in the baseline column.",
        "Enter a numeric target in the target column.",
        "Starts with 'roll out'. Check that this measures an outcome.",
    ]


def test_checks_the_opening_verb_without_matching_parts_of_words():
    assert lint_result("Better support", "Increase shipments delivered on time", "81%", "90%") == []
    assert lint_result("Better support", "SHIP five onboarding improvements", "0", "5") == [
        "Starts with 'ship'. Check that this measures an outcome.",
    ]


def test_lint_flags_missing_text_non_numeric_values_and_mixed_percent_notation():
    assert lint_result("", "", "NaN", "Q2") == [
        "Add an objective for this key result.",
        "Describe the key result and name the metric.",
        "Enter a numeric baseline in the baseline column.",
        "Enter a numeric target in the target column.",
    ]
    assert lint_result("Better support", "Raise first response rate", "42%", "0.55") == [
        "Use the same percent notation for baseline and target.",
    ]


def test_cli_reports_example_counts_and_supports_strict_exit(tmp_path, capsys):
    example = Path(__file__).resolve().parents[1] / "examples" / "okr_lint.csv"
    args = ["okr-lint", str(example)]
    assert main(args) == 0
    report = capsys.readouterr().out
    # Lines 2 and 6 have a complete outcome; lines 3, 4 and 5 each need review.
    assert "passed: 2 | review: 3 | skipped: 0" in report
    for line in (3, 4, 5):
        assert f"Line {line} |" in report
    assert main([*args, "--strict"]) == 1
    assert capsys.readouterr().out == report

    clean = tmp_path / "clean.csv"
    clean.write_text("objective,key_result,baseline,target\nSupport,Reduce ticket volume,10,0\n", encoding="utf-8-sig")
    assert main(["okr-lint", str(clean), "--strict"]) == 0
    assert "passed: 1 | review: 0 | skipped: 0" in capsys.readouterr().out


def test_cli_keeps_source_line_numbers_after_multiline_and_malformed_rows(tmp_path, capsys):
    path = tmp_path / "mixed.csv"
    path.write_text('objective,key_result,baseline,target\nSupport,"Reduce\nmedian response time",10,5\n'
                    'wrong,width\nSupport,Publish FAQs,0,1\n', encoding="utf-8")
    assert main(["okr-lint", str(path), "--strict"]) == 1
    report = capsys.readouterr().out
    assert "passed: 1 | review: 1 | skipped: 1" in report
    assert report.index("Line 4 | Malformed row (skipped)") < report.index("Line 5 | Support / Publish FAQs")


@pytest.mark.parametrize("content, error", [
    ("objective,target\nSupport,10\n", "missing columns: key_result, baseline"),
    ("objective,key_result,baseline,target\n", "the CSV has no key result rows"),
    ('objective,key_result,baseline,target\n"unfinished\n', "line 2: invalid CSV"),
])
def test_cli_reports_unusable_input(tmp_path, capsys, content, error):
    path = tmp_path / "bad.csv"
    path.write_text(content, encoding="utf-8")
    assert main(["okr-lint", str(path)]) == 2
    assert error in capsys.readouterr().err
