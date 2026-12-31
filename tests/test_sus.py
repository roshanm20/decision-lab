from pathlib import Path

import pytest

from decisionlab.cli import main
from decisionlab.product.sus import grade, load_replies, mean_interval, score


FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "sus_replies.csv"


def test_hand_scored_extremes_and_middle(capsys):
    # Five odd 4s and five even 4s: 40 contribution points times 2.5.
    assert score([5, 1] * 5) == 100
    assert score([1, 5] * 5) == 0
    assert score([4, 2] * 5) == 75
    replies, issues = load_replies(FIXTURE)
    assert issues == [] and [value for _, value in replies] == [100, 75, 50, 25]
    assert main(["sus", str(FIXTURE)]) == 0
    assert "Mean SUS: 62.5 | Broad grade: D" in capsys.readouterr().out


def test_interval_is_reproducible_and_within_observed_range():
    assert mean_interval([25, 50, 75, 100]) == mean_interval([25, 50, 75, 100])
    low, high = mean_interval([25, 50, 75, 100])
    assert 25 <= low <= high <= 100


@pytest.mark.parametrize("answers", [[5] * 9, [6] * 10, [0] * 10])
def test_bad_answers_refused(answers):
    with pytest.raises(ValueError, match="ten whole-number"):
        score(answers)


def test_bad_row_has_line_and_nonzero_exit(tmp_path, capsys):
    path = tmp_path / "bad.csv"
    path.write_text(FIXTURE.read_text() + "R5,5,1,5,1,5,1,5,1,5,blank,illustrative\n")
    assert main(["sus", str(path)]) == 1
    assert "Line 6:" in capsys.readouterr().out


def test_duplicate_id_refused(tmp_path, capsys):
    path = tmp_path / "duplicate.csv"
    path.write_text(FIXTURE.read_text() + "R1,5,1,5,1,5,1,5,1,5,1,illustrative\n")
    assert main(["sus", str(path)]) == 2
    assert "duplicate respondent" in capsys.readouterr().err


def test_broad_grade_boundaries():
    assert [grade(x) for x in (78.9, 72.6, 62.7, 51.7, 51.6)] == ["A", "B", "C", "D", "F"]


def test_displayed_mean_and_grade_agree(tmp_path, capsys):
    path = tmp_path / "boundary.csv"
    lines = FIXTURE.read_text().splitlines()
    rows = [lines[0]]
    # 39 scores of 62.5 and one of 70 give 62.6875, displayed as 62.7.
    rows.extend(f"R{i},1,2,2,2,4,2,4,2,4,2,illustrative" for i in range(39))
    rows.append("R39,2,2,4,2,4,2,4,2,4,2,illustrative")
    path.write_text("\n".join(rows) + "\n")
    assert main(["sus", str(path)]) == 0
    assert "Mean SUS: 62.7 | Broad grade: C" in capsys.readouterr().out
