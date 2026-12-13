from datetime import date
from pathlib import Path

from decisionlab.bi.stickiness import active_counts
from decisionlab.cli import main


def test_counts_each_user_once_and_respects_both_window_edges():
    # Today: Ada, Ben. Add Chi for the week and Dev, Eva for the month.
    events = [
        ("future", date(2026, 5, 1)),
        ("ada", date(2026, 4, 30)),
        ("ada", date(2026, 4, 30)),
        ("ada", date(2026, 4, 29)),
        ("ben", date(2026, 4, 30)),
        ("chi", date(2026, 4, 24)),
        ("dev", date(2026, 4, 23)),
        ("eva", date(2026, 4, 1)),
        ("too-old", date(2026, 3, 31)),
    ]
    assert active_counts(events, date(2026, 4, 30)) == {"DAU": 2, "WAU": 3, "MAU": 5}


def test_cli_defaults_to_latest_event_and_reports_ratios(capsys):
    example = Path(__file__).resolve().parents[1] / "examples" / "stickiness_events.csv"
    assert main(["stickiness", str(example)]) == 0
    out = capsys.readouterr().out
    assert "through 2026-04-30" in out
    assert "DAU / MAU: 40.0%" in out
    assert "WAU / MAU: 60.0%" in out


def test_cli_reports_bad_rows_and_keeps_valid_events(tmp_path, capsys):
    events = tmp_path / "events.csv"
    events.write_text(
        "user,date\n,2026-04-30\nbad,2026-02-30\nshort\n\ngood,2026-04-30\n",
        encoding="utf-8",
    )
    assert main(["stickiness", str(events)]) == 0
    out = capsys.readouterr().out
    assert "line 2: blank user" in out
    assert "line 3: expected a YYYY-MM-DD date" in out
    assert "line 4: wrong number of columns" in out
    assert "MAU (30 days): 1" in out


def test_cli_reports_undefined_ratios_when_no_users_in_windows(tmp_path, capsys):
    events = tmp_path / "events.csv"
    events.write_text("user,date\nada,2026-05-01\n", encoding="utf-8")
    assert main(["stickiness", str(events), "--as-of", "2026-04-30"]) == 0
    out = capsys.readouterr().out
    assert "MAU (30 days): 0" in out
    assert out.count("undefined (no monthly active users)") == 2


def test_cli_rejects_bad_report_date(capsys):
    assert main(["stickiness", "unused.csv", "--as-of", "2026-04-31"]) == 2
    assert "expected a YYYY-MM-DD date" in capsys.readouterr().err


def test_cli_rejects_missing_columns_and_empty_exports(tmp_path, capsys):
    events = tmp_path / "events.csv"
    events.write_text("user,timestamp\nada,2026-04-30\n", encoding="utf-8")
    assert main(["stickiness", str(events)]) == 2
    assert "exactly one user column and one date column" in capsys.readouterr().err

    events.write_text("user,date\n", encoding="utf-8")
    assert main(["stickiness", str(events)]) == 2
    assert "no valid events" in capsys.readouterr().err
