import json
import sqlite3
from contextlib import closing
from http.client import HTTPConnection
from http.server import HTTPServer
from pathlib import Path
from threading import Thread

import pytest

from decisionlab.cli import main
from decisionlab.marketing.gtm_handoff import MAX_BODY_BYTES, SCHEMA, make_handler, parse_event


def qualification(**updates):
    return {
        "event_id": "ev-1", "handoff_id": "h-1", "type": "qualified",
        "occurred_at": "2026-12-18T12:00:00Z", "account_id": "ac-01", "owner_id": "ae-north",
        **updates,
    }


def test_fixture_reports_one_overdue_and_one_waiting_handoff(capsys):
    fixture = Path(__file__).resolve().parents[1] / "examples" / "gtm_handoff.jsonl"
    assert main(["gtm-handoff", "replay", str(fixture), "--as-of", "2026-12-19T12:00:00Z"]) == 0
    report = capsys.readouterr().out
    assert "stored: 5 | duplicates: 1 | rejected: 0" in report
    assert "open: 2 | overdue: 1" in report
    # The first is two days plus four hours old. The second started at 08:00 that day.
    assert "h-101    ac-01    ae-north   52.0  OVERDUE" in report
    assert "h-102    ac-02    ae-west     4.0  WAITING" in report
    assert "h-103" not in report


def test_replay_keeps_valid_rows_and_reports_conflicts_and_bad_lines(tmp_path, capsys):
    path = tmp_path / "mixed.jsonl"
    path.write_bytes(b"\n".join((
        json.dumps(qualification()).encode("utf-8-sig"), b"{broken", b"\xff",
        json.dumps(qualification(owner_id="ae-west")).encode(),
        json.dumps(qualification(event_id="ev-2", handoff_id="h-2")).encode(),
    )))
    database = tmp_path / "state #1.sqlite3"
    as_of = "2026-12-19T12:00:00Z"
    assert main(["gtm-handoff", "replay", str(path), "--db", str(database), "--as-of", as_of]) == 1
    report = capsys.readouterr().out
    assert "Line 2:" in report
    assert "Line 3: 'utf-8' codec can't decode" in report
    assert "Line 4: event_id 'ev-1' already has different details" in report
    assert "stored: 2 | duplicates: 0 | rejected: 3" in report
    assert main(["gtm-handoff", "queue", "--db", str(database), "--as-of", as_of]) == 0
    report = capsys.readouterr().out
    assert "open: 2 | overdue: 2" in report  # Overdue exactly at 24 hours.
    assert "ae-west" not in report


def test_an_acceptance_older_than_qualification_does_not_close_a_handoff(tmp_path, capsys):
    old_acceptance = {"event_id": "ev-0", "handoff_id": "h-1", "type": "accepted",
                      "occurred_at": "2026-12-18T11:59:59Z"}
    path = tmp_path / "history.jsonl"
    path.write_text(json.dumps(old_acceptance) + "\n" + json.dumps(qualification()), encoding="utf-8")
    assert main(["gtm-handoff", "replay", str(path), "--as-of", "2026-12-18T12:00:00Z"]) == 0
    assert "open: 1 | overdue: 0" in capsys.readouterr().out


def test_fractional_seconds_and_offsets_have_one_canonical_time():
    direct = parse_event(qualification(occurred_at="2026-12-18T12:00:00.1Z"))
    offset = parse_event(qualification(occurred_at="2026-12-18T17:30:00.100000+05:30"))
    assert direct == offset
    assert direct.occurred_at == "2026-12-18T12:00:00.100000+00:00"


@pytest.mark.parametrize("changes, message", [
    ({"event_id": ""}, "event_id"),
    ({"handoff_id": "has a space"}, "handoff_id"),
    ({"owner_id": None}, "owner_id"),
    ({"account_id": 12}, "account_id"),
    ({"type": ["qualified"]}, "type must be qualified or accepted"),
    ({"occurred_at": "2026-12-18T12:00:00"}, "timestamp with a time zone"),
    ({"occurred_at": "2026-13-18T12:00:00Z"}, "timestamp with a time zone"),
])
def test_invalid_event_fields_have_clear_errors(changes, message):
    with pytest.raises(ValueError, match=message):
        parse_event(qualification(**changes))


def test_queue_does_not_create_a_missing_database(tmp_path, capsys):
    missing = tmp_path / "missing.sqlite3"
    assert main(["gtm-handoff", "queue", "--db", str(missing)]) == 2
    assert "handoff database" in capsys.readouterr().err
    assert not missing.exists()


def test_loopback_webhook_distinguishes_retry_conflict_invalid_input_and_busy_store(tmp_path):
    path = tmp_path / "webhooks.sqlite3"
    with closing(sqlite3.connect(path, check_same_thread=False, timeout=0.05)) as database:
        database.executescript(SCHEMA)
        with HTTPServer(("127.0.0.1", 0), make_handler(database)) as server:
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
            thread.start()
            try:
                with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=3)) as client:
                    cases = [
                        (json.dumps(qualification()), 201, {"result": "stored"}),
                        (json.dumps(qualification()), 200, {"result": "duplicate"}),
                        (json.dumps(qualification(owner_id="ae-west")), 409,
                         {"error": "event_id 'ev-1' already has different details"}),
                        ("[]", 400, {"error": "expected a JSON object"}),
                        (" " * (MAX_BODY_BYTES + 1), 413, {"error": "request body exceeds 64 KiB"}),
                    ]
                    for body, status, payload in cases:
                        client.request("POST", "/events", body=body, headers={"Content-Type": "application/json"})
                        response = client.getresponse()
                        assert response.status == status
                        assert json.loads(response.read()) == payload

                    new_event = json.dumps(qualification(event_id="ev-2", handoff_id="h-2"))
                    with closing(sqlite3.connect(path)) as writer:
                        writer.execute("BEGIN IMMEDIATE")
                        client.request("POST", "/events", body=new_event)
                        busy = client.getresponse()
                        assert busy.status == 503
                        assert busy.getheader("Retry-After") == "3"
                        assert json.loads(busy.read()) == {"error": "database write failed"}

                    client.request("POST", "/events", body=new_event)
                    recovered = client.getresponse()
                    assert recovered.status == 201
                    assert json.loads(recovered.read()) == {"result": "stored"}
            finally:
                server.shutdown()
                thread.join()
        assert database.execute("SELECT event_id, owner_id FROM handoff_events ORDER BY event_id").fetchall() == [
            ("ev-1", "ae-north"), ("ev-2", "ae-north"),
        ]
