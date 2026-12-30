from pathlib import Path

from decisionlab.cli import main
from decisionlab.marketing.utm_audit import audit, clean, load_urls


FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "utm_audit.csv"


def test_clean_mapping_and_review_findings(capsys):
    assert clean(" Paid_Social ") == "paid-social"
    records, issues = load_urls(FIXTURE)
    rows = audit(records)
    assert issues == [] and len(rows) == 3
    assert rows[0][1:4] == ("linkedin", "paid-social", "spring-launch")
    assert "normalise utm_source" in rows[0][4]
    assert "review campaign near spring-lauch" in rows[0][4]
    assert "missing utm_medium" in rows[2][4]
    assert main(["utm-audit", str(FIXTURE)]) == 0
    assert "URLs: 3" in capsys.readouterr().out


def test_bad_url_and_repeated_parameter_get_line_numbers(tmp_path, capsys):
    path = tmp_path / "bad.csv"
    path.write_text(FIXTURE.read_text() +
                    "relative/path,illustrative\n"
                    "https://example.com/?utm_source=a&utm_source=b,illustrative\n"
                    "http://[broken,illustrative\n"
                    "https://example.com:bad/path,illustrative\n")
    assert main(["utm-audit", str(path)]) == 1
    out = capsys.readouterr().out
    assert "Line 5: expected" in out and "Line 6: repeated utm_source" in out
    assert "Line 7: expected" in out
    assert "Line 8: expected" in out


def test_unrelated_source_is_not_a_near_duplicate():
    rows = audit([(2, {"utm_source": "email", "utm_medium": "newsletter", "utm_campaign": "spring-launch"}),
                  (3, {"utm_source": "ads", "utm_medium": "cpc", "utm_campaign": "spring-lauch"})])
    assert all("review campaign" not in row[4] for row in rows)


def test_missing_group_does_not_create_fuzzy_match():
    rows = audit([(2, {"utm_campaign": "spring-launch", "utm_source": "---"}),
                  (3, {"utm_campaign": "spring-lauch", "utm_source": "---"})])
    assert all("review campaign" not in row[4] for row in rows)
    assert all("missing utm_source" in row[4] for row in rows)


def test_near_duplicate_pair_is_reported_on_both_rows():
    rows = audit([(2, {"utm_source": "email", "utm_medium": "email", "utm_campaign": "tide-abcde"}),
                  (3, {"utm_source": "email", "utm_medium": "email", "utm_campaign": "diet-abcde"})])
    assert "review campaign near diet-abcde" in rows[0][4]
    assert "review campaign near tide-abcde" in rows[1][4]
