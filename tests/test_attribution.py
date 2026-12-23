from datetime import datetime, timezone
from pathlib import Path

import pytest

from decisionlab.cli import main
from decisionlab.marketing.attribution import allocate, analyse


FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "attribution_touches.csv"


def touch(channel, day, converted):
    return {"channel": channel, "time": datetime(2026, 1, day, tzinfo=timezone.utc),
            "converted": converted}


def test_two_touches_seven_days_apart_have_hand_worked_decay_credit():
    credit = allocate([touch("Search", 1, False), touch("Email", 8, True)], 7)
    assert credit["Search"] == pytest.approx(
        {"first": 1, "last": 0, "linear": 0.5, "time_decay": 1 / 3})
    assert credit["Email"] == pytest.approx(
        {"first": 0, "last": 1, "linear": 0.5, "time_decay": 2 / 3})


def test_fixture_totals_conserve_two_conversions(capsys):
    totals, conversions, unconverted, issues = analyse(FIXTURE, 7)
    assert (conversions, unconverted, issues) == (2, 1, [])
    for model in ("first", "last", "linear", "time_decay"):
        assert sum(row[model] for row in totals.values()) == pytest.approx(2)
    assert totals["Direct"]["first"] == totals["Direct"]["time_decay"] == 1
    assert main(["attribution", str(FIXTURE)]) == 0
    output = capsys.readouterr().out
    assert "Search" in output and "0.333" in output
    assert "Largest model disagreement: Email (1.000 conversions)" in output


@pytest.mark.parametrize("row,message", [
    ("u-1,2026-01-01,Search,1", "time zone"),
    ("u-1,2026-01-01T00:00:00Z,Search,yes", "converted must be 0 or 1"),
    ("u-1,2026-01-01T00:00:00Z,,1", "user and channel"),
])
def test_invalid_row_has_line_number_and_no_partial_credit(tmp_path, row, message, capsys):
    path = tmp_path / "touches.csv"
    path.write_text("user,time,channel,converted\n" + row + "\n"
                    "u-1,2026-01-08T00:00:00Z,Email,1\n", encoding="utf-8")
    assert main(["attribution", str(path)]) == 1
    output = capsys.readouterr().out
    assert "Line 2:" in output and message in output
    assert "Conversions: 0" in output


def test_second_conversion_is_refused_for_that_user(tmp_path, capsys):
    path = tmp_path / "two.csv"
    path.write_text("user,time,channel,converted\n"
                    "u-1,2026-01-01T00:00:00Z,Search,1\n"
                    "u-1,2026-01-02T00:00:00Z,Email,1\n", encoding="utf-8")
    assert main(["attribution", str(path)]) == 1
    assert "expected exactly one conversion" in capsys.readouterr().out


def test_touch_after_conversion_is_refused(tmp_path, capsys):
    path = tmp_path / "late.csv"
    path.write_text("user,time,channel,converted\n"
                    "u-1,2026-01-01T00:00:00Z,Search,1\n"
                    "u-1,2026-01-02T00:00:00Z,Email,0\n", encoding="utf-8")
    assert main(["attribution", str(path)]) == 1
    report = capsys.readouterr().out
    assert "Conversions: 0" in report and "last touchpoint" in report


def test_file_order_does_not_replace_time_order(tmp_path):
    path = tmp_path / "reversed.csv"
    path.write_text("user,time,channel,converted\n"
                    "u-1,2026-01-08T00:00:00Z,Email,1\n"
                    "u-1,2026-01-01T00:00:00Z,Search,0\n", encoding="utf-8")
    totals, conversions, _, issues = analyse(path, 7)
    assert conversions == 1 and not issues
    assert totals["Search"]["first"] == 1
    assert totals["Email"]["last"] == 1


def test_wrong_width_row_withholds_partial_conversion_credit(tmp_path, capsys):
    path = tmp_path / "short.csv"
    path.write_text("user,time,channel,converted\n"
                    "u-1,2026-01-01T00:00:00Z,Search\n"
                    "u-1,2026-01-08T00:00:00Z,Email,1\n", encoding="utf-8")
    assert main(["attribution", str(path)]) == 1
    output = capsys.readouterr().out
    assert "Line 2: wrong number" in output
    assert "Attribution withheld" in output
    assert "Conversions:" not in output


def test_blank_user_row_withholds_all_credit(tmp_path, capsys):
    path = tmp_path / "unknown.csv"
    path.write_text("user,time,channel,converted\n"
                    ",2026-01-01T00:00:00Z,Search,0\n"
                    "u-1,2026-01-08T00:00:00Z,Email,1\n", encoding="utf-8")
    assert main(["attribution", str(path)]) == 1
    output = capsys.readouterr().out
    assert "Line 2: user and channel are required" in output
    assert "Attribution withheld" in output
    assert "Conversions:" not in output


def test_out_of_range_offset_is_a_row_issue(tmp_path, capsys):
    path = tmp_path / "boundary.csv"
    path.write_text("user,time,channel,converted\n"
                    "u-1,0001-01-01T00:00:00+14:00,Search,0\n"
                    "u-1,2026-01-08T00:00:00Z,Email,1\n", encoding="utf-8")
    assert main(["attribution", str(path)]) == 1
    output = capsys.readouterr().out
    assert "Line 2: time must be" in output
    assert "Conversions: 0" in output


def test_bad_half_life_is_refused(capsys):
    assert main(["attribution", str(FIXTURE), "--half-life-days", "nan"]) == 2
    assert "positive finite" in capsys.readouterr().err
