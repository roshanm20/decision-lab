from datetime import date
from pathlib import Path

import pytest

from decisionlab.bi.profile import missing_ranges, outlier_fences
from decisionlab.cli import main


def test_fences_match_hand_interpolation():
    # On eight sorted points inclusive quartile positions are 1.75 and 5.25
    # with zero-based indexing: 11.75 and 15.25. Their difference is 3.5.
    assert outlier_fences([100, 10, 11, 16, 12, 13, 14, 15]) == (6.5, 20.5)


def test_gaps_are_inclusive_ranges_across_leap_day():
    days = [date(2024, 3, 4), date(2024, 2, 28), date(2024, 3, 2), date(2024, 2, 28)]
    assert missing_ranges(days) == [
        (date(2024, 2, 29), date(2024, 3, 1)),
        (date(2024, 3, 3), date(2024, 3, 3)),
    ]


def test_cli_reports_the_example_results(capsys):
    example = Path(__file__).resolve().parents[1] / "examples" / "profile_orders.csv"
    assert main(["profile", str(example), "--key", "order_id", "--date", "order_date", "--numeric", "amount"]) == 0
    out = capsys.readouterr().out
    assert "PASS Rows: 8 usable, 0 malformed" in out
    assert "12.5%" in out
    assert "repeated keys = 1, extra rows = 1, blank keys = 0" in out
    assert "  same key on lines 5, 6" in out
    assert "missing days = 1" in out
    assert "  2026-12-03" in out
    assert "outside [6.5, 20.5] = 1" in out
    assert "  line 9: 100" in out


def test_cli_passes_clean_data_with_a_composite_key(tmp_path, capsys):
    path = tmp_path / "clean.csv"
    path.write_text("order,item,day,amount\n001,A,2026-12-01,1\n001,B,2026-12-02,2\n"
                    "002,A,2026-12-03,3\n002,B,2026-12-04,4\n", encoding="utf-8-sig")
    assert main(["profile", str(path), "--key", "order", "--key", "item", "--date", "day", "--numeric", "amount"]) == 0
    out = capsys.readouterr().out
    assert out.count("PASS ") == 5
    assert "WARN " not in out


def test_cli_preserves_source_lines_after_a_multiline_field_and_bad_width(tmp_path, capsys):
    path = tmp_path / "mixed.csv"
    path.write_text('key,day,amount\n"first\nkey",2026-12-01,10\nshort,2026-12-02\n'
                    ',2026-02-30,NaN\nsecond,2026-12-03,not-a-number\nthird,2026-12-03,inf\n',
                    encoding="utf-8")
    assert main(["profile", str(path), "--key", "key", "--date", "day", "--numeric", "amount"]) == 0
    out = capsys.readouterr().out
    assert "WARN Rows: 4 usable, 1 malformed" in out
    assert "line 4: expected 3 cells, found 2, skipped" in out
    assert "line 5: key has a blank component" in out
    assert "line 5: expected a YYYY-MM-DD date" in out
    assert "need at least 4 finite values, found 1" in out
    for line in (5, 6, 7):
        assert f"line {line}: expected a finite number" in out


def test_empty_profile_warns_even_when_flags_are_supplied(tmp_path, capsys):
    path = tmp_path / "empty.csv"
    path.write_text("key,day,x\n", encoding="utf-8")
    assert main(["profile", str(path), "--key", "key", "--date", "day", "--numeric", "x"]) == 0
    out = capsys.readouterr().out
    assert out.count("WARN ") == 5
    assert "PASS " not in out


@pytest.mark.parametrize("text, flags, error", [
    ("x,x\n1,2\n", [], "header with non-blank, unique column names"),
    ("", [], "header with non-blank, unique column names"),
    ('x,y\n"unterminated,2\n', [], "line 2: invalid CSV"),
    ("x,y\n1,2\n", ["--date", "absent"], "columns not found: absent"),
    ("x,y\n1,2\n", ["--key", "x", "--key", "x"], "list each --key or --numeric column only once"),
])
def test_cli_rejects_unusable_inputs(tmp_path, capsys, text, flags, error):
    path = tmp_path / "bad.csv"
    path.write_text(text, encoding="utf-8")
    assert main(["profile", str(path), *flags]) == 2
    assert error in capsys.readouterr().err
