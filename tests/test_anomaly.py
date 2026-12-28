from datetime import date, timedelta
from pathlib import Path

import pytest

from decisionlab.bi.anomaly import load_days, score_days
from decisionlab.cli import main


FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "anomaly_daily.csv"


def test_fixture_has_one_hand_worked_weekday_adjusted_spike(capsys):
    days, issues = load_days(FIXTURE)
    flagged, baselines, centre, mad, missing = score_days(days)
    assert issues == [] and missing == 0 and len(days) == 35
    assert baselines[2] == 111  # Wednesdays: 108, 109, 140, 111, 112.
    assert centre == 0 and mad == 1
    assert len(flagged) == 1
    day, value, baseline, deviation, score = flagged[0]
    assert (day, value, baseline, deviation) == (date(2026, 1, 21), 140, 111, 29)
    assert score == pytest.approx(0.6745 * 29)
    assert main(["anomaly", str(FIXTURE)]) == 0
    output = capsys.readouterr().out
    assert "Flagged: 1" in output and "2026-01-21" in output


def test_weekday_adjustment_does_not_flag_normal_weekend_pattern():
    start = date(2026, 1, 5)
    days = [(start + timedelta(days=i), 100 if i % 7 < 5 else 20) for i in range(28)]
    flagged, _, _, mad, missing = score_days(days)
    assert flagged == [] and mad == 0 and missing == 0


def test_zero_mad_flags_difference_without_claiming_a_z_score():
    start = date(2026, 1, 5)
    days = [(start + timedelta(days=i), 101 if i == 2 else 100) for i in range(35)]
    flagged, _, _, mad, _ = score_days(days)
    assert mad == 0 and len(flagged) == 1
    assert flagged[0][4] is None


@pytest.mark.parametrize("bad,message", [
    ("2026-02-30,100", "expected a YYYY-MM-DD date"),
    ("2026-01-01,nan", "finite"),
    ("2026-01-01,1000000000000", "below 1 trillion"),
])
def test_bad_rows_get_line_numbers(tmp_path, bad, message, capsys):
    path = tmp_path / "bad.csv"
    path.write_text(FIXTURE.read_text(encoding="utf-8") + bad + ",illustrative\n", encoding="utf-8")
    assert main(["anomaly", str(path)]) == 1
    output = capsys.readouterr().out
    assert "Line 37:" in output and message in output


def test_duplicate_date_refuses_ambiguous_daily_grain(tmp_path, capsys):
    path = tmp_path / "duplicates.csv"
    path.write_text(FIXTURE.read_text(encoding="utf-8") + "2026-01-05,99,illustrative\n", encoding="utf-8")
    assert main(["anomaly", str(path)]) == 2
    assert "duplicate date" in capsys.readouterr().err


def test_short_series_and_bad_threshold_are_refused(capsys):
    with pytest.raises(ValueError, match="at least four"):
        score_days([(date(2026, 1, 5), 100)])
    assert main(["anomaly", str(FIXTURE), "--threshold", "nan"]) == 2
    assert "positive finite" in capsys.readouterr().err


def test_rejected_row_is_reported_even_if_it_makes_weekday_sample_too_short(tmp_path, capsys):
    path = tmp_path / "short.csv"
    lines = FIXTURE.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(line for line in lines if not line.startswith("2026-01-05,"))
                    .replace("2026-01-12,", "2026-01-12,broken,") + "\n", encoding="utf-8")
    assert main(["anomaly", str(path)]) == 2
    output = capsys.readouterr()
    assert "Line 8:" in output.out
    assert "too few for Mon" in output.err


def test_small_rate_anomaly_displays_actual_difference(tmp_path, capsys):
    path = tmp_path / "rates.csv"
    start = date(2026, 1, 5)
    rows = ["date,value"]
    rows.extend(f"{start + timedelta(days=i)},{0.1201 if i == 16 else 0.12}"
                for i in range(35))
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    assert main(["anomaly", str(path)]) == 0
    output = capsys.readouterr().out
    assert "0.1201" in output and "+0.0001" in output
