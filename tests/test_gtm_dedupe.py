import csv
import json
from pathlib import Path

import pytest

from decisionlab.cli import main
from decisionlab.marketing.gtm_dedupe import normalise_domain, normalise_name, parse_record, plan


FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "gtm_dedupe.csv"


def record(record_id, name, domain, created, owner="ae-1", email=""):
    return parse_record({"record_id": record_id, "company_name": name, "domain": domain,
                         "created_at": created, "owner": owner, "email": email})


def test_fixture_plan_is_safe_and_preserves_oldest_owner(capsys):
    assert main(["gtm-dedupe", str(FIXTURE), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert len(result["auto_merge"]) == 1
    assert result["auto_merge"][0]["keep"] == "ac-101"
    assert result["auto_merge"][0]["owner"] == "ae-north"
    assert result["auto_merge"][0]["merge"] == ["ac-204"]
    assert {(r["left"], r["right"]) for r in result["needs_review"]} == {
        ("ac-101", "ac-305"), ("ac-410", "ac-515")}
    assert [g["keep"] for g in result["distinct"]] == ["ac-620"]


def test_name_and_domain_normalisation_do_not_collapse_subdomains():
    assert normalise_name("Acme Pvt Ltd") == "acme"
    assert normalise_name("Acme B.V.") == "acme"
    assert normalise_domain("HTTPS://WWW.Acme.IO/contact") == "acme.io"
    assert normalise_domain("shop.acme.io") == "shop.acme.io"


def test_personal_email_never_becomes_merge_key():
    rows = [record("a", "Atlas GmbH", "", "2024-01-01", email="person@gmail.com"),
            record("b", "Other Ltd", "", "2024-01-02", email="someone@gmail.com")]
    result = plan(rows)
    assert result["auto_merge"] == []
    assert len(result["distinct"]) == 2


def test_oldest_record_is_kept_even_when_input_order_reversed():
    rows = [record("new", "Atlas Inc", "atlas.com", "2025-01-01", "ae-new"),
            record("old", "Atlas GmbH", "atlas.com", "2024-01-01", "ae-old")]
    assert plan(rows)["auto_merge"][0]["keep"] == "old"
    assert plan(rows)["auto_merge"][0]["owner"] == "ae-old"


def test_unrelated_names_sharing_a_site_need_review():
    rows = [record("a", "Atlas GmbH", "shared.example", "2024-01-01"),
            record("b", "Blue River Ltd", "shared.example", "2025-01-01")]
    result = plan(rows)
    assert result["auto_merge"] == []
    assert result["needs_review"][0]["reason"] == "shared domain, different names"


def test_accented_names_sharing_a_site_are_not_auto_merged():
    rows = [record("a", "Müller GmbH", "shared.example", "2024-01-01"),
            record("b", "Möller GmbH", "shared.example", "2025-01-01")]
    result = plan(rows)
    assert result["auto_merge"] == []
    assert result["needs_review"][0]["reason"] == "shared domain, different names"


@pytest.mark.parametrize("bad,message", [
    ({"created_at": "2025-02-30"}, "created_at"),
    ({"domain": "example..com"}, "invalid domain"),
    ({"domain": "atlas.com", "email": "a@other.com"}, "disagree"),
    ({"record_id": ""}, "record_id"),
    ({"email": "bad"}, "email"),
    ({"domain": "", "email": "a@atlas.com/path"}, "email"),
    ({"domain": "", "email": "a@"}, "email"),
])
def test_bad_records_are_refused(bad, message):
    data = {"record_id": "a", "company_name": "Atlas GmbH", "domain": "atlas.com",
            "created_at": "2025-01-01", "owner": "ae-a", **bad}
    with pytest.raises(ValueError, match=message):
        parse_record(data)


def test_jsonl_keeps_good_rows_and_reports_bad_line(tmp_path, capsys):
    path = tmp_path / "accounts.jsonl"
    good = {"record_id": "a", "company_name": "Atlas GmbH", "domain": "atlas.com",
            "created_at": "2025-01-01", "owner": "ae-a"}
    path.write_text(json.dumps(good) + "\n{bad json\n", encoding="utf-8")
    assert main(["gtm-dedupe", str(path), "--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert len(result["distinct"]) == 1
    assert result["issues"][0].startswith("Line 2:")


def test_jsonl_reports_invalid_utf8_and_keeps_neighbors(tmp_path, capsys):
    path = tmp_path / "accounts.jsonl"
    good = {"record_id": "a", "company_name": "Atlas", "domain": "atlas.com",
            "created_at": "2025-01-01", "owner": "ae-a"}
    path.write_bytes(json.dumps(good).encode() + b"\n\xff\n" +
                     json.dumps({**good, "record_id": "b", "company_name": "Other",
                                 "domain": "other.com"}).encode() + b"\n")
    assert main(["gtm-dedupe", str(path), "--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert len(result["distinct"]) == 2
    assert result["issues"][0].startswith("Line 2:")


def test_csv_rejects_bad_width_and_keeps_good_rows(tmp_path, capsys):
    path = tmp_path / "accounts.csv"
    path.write_text("record_id,company_name,domain,created_at,owner\n"
                    "a,Atlas GmbH,atlas.com,2025-01-01,ae-a\n"
                    "b,Missing fields\n", encoding="utf-8")
    assert main(["gtm-dedupe", str(path), "--json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["distinct"][0]["keep"] == "a"
    assert "Line 3: wrong number" in result["issues"][0]


def test_duplicate_ids_stop_plan(tmp_path, capsys):
    path = tmp_path / "duplicate.csv"
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["record_id", "company_name", "domain", "created_at", "owner"])
        writer.writerow(["a", "Atlas", "atlas.com", "2025-01-01", "ae-a"])
        writer.writerow(["a", "Else", "else.com", "2025-01-02", "ae-b"])
    assert main(["gtm-dedupe", str(path)]) == 2
    assert "duplicate record_id" in capsys.readouterr().err


def test_duplicate_csv_headers_stop_plan(tmp_path, capsys):
    path = tmp_path / "duplicate_header.csv"
    path.write_text("record_id,company_name,domain,domain,created_at,owner\n"
                    "a,Atlas,atlas.com,other.com,2025-01-01,ae-a\n", encoding="utf-8")
    assert main(["gtm-dedupe", str(path)]) == 2
    assert "unique column names" in capsys.readouterr().err
