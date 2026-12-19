"""Keep a sales handoff queue correct when webhook deliveries retry or arrive late."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import NamedTuple, Optional

from decisionlab.common import format_table

TOOL = {
    "name": "gtm-handoff",
    "persona": "marketing",
    "title": "Sales handoff queue from webhook events",
    "summary": "Replays sales webhooks into SQLite and shows which qualified handoffs are waiting for an account executive.",
    "doc": "docs/tools/gtm-handoff.md",
}

IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
TIMESTAMP = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})"
    r"(?:\.([0-9]{1,6}))?(Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)
MAX_BODY_BYTES = 64 * 1024

SCHEMA = """
CREATE TABLE IF NOT EXISTS handoff_events (
    event_id TEXT NOT NULL PRIMARY KEY,
    handoff_id TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN ('qualified', 'accepted')),
    occurred_at TEXT NOT NULL,
    account_id TEXT,
    owner_id TEXT
);
CREATE INDEX IF NOT EXISTS handoff_event_history
    ON handoff_events (event_type, handoff_id, occurred_at, event_id);
"""

OPEN_HANDOFFS = """
WITH qualifications AS (
    SELECT handoff_id, account_id, owner_id, occurred_at,
           ROW_NUMBER() OVER (PARTITION BY handoff_id ORDER BY occurred_at, event_id) AS position
    FROM handoff_events
    WHERE event_type = 'qualified' AND occurred_at <= :as_of
)
SELECT q.handoff_id, q.account_id, q.owner_id, q.occurred_at
FROM qualifications AS q
WHERE q.position = 1 AND NOT EXISTS (
    SELECT 1
    FROM handoff_events AS a
    WHERE a.event_type = 'accepted' AND a.handoff_id = q.handoff_id
      AND a.occurred_at BETWEEN q.occurred_at AND :as_of
)
ORDER BY q.occurred_at, q.handoff_id
"""


class Event(NamedTuple):
    event_id: str
    handoff_id: str
    event_type: str
    occurred_at: str
    account_id: Optional[str]
    owner_id: Optional[str]


class EventConflict(ValueError):
    """An event ID identifies a different stored event."""


def parse_time(value: str) -> datetime:
    match = TIMESTAMP.fullmatch(value) if isinstance(value, str) else None
    if match:
        clock, fraction, zone = match.groups()
        offset = "+00:00" if zone == "Z" else zone
        try:
            return datetime.fromisoformat(f"{clock}.{(fraction or '').ljust(6, '0')}{offset}").astimezone(timezone.utc)
        except (ValueError, OverflowError):
            pass
    raise ValueError("expected an ISO 8601 timestamp with a time zone")


def parse_event(payload) -> Event:
    if not isinstance(payload, dict):
        raise ValueError("expected a JSON object")

    def identifier(field):
        value = payload.get(field)
        if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
            raise ValueError(f"{field} must be an identifier of up to 128 characters")
        return value

    event_id, handoff_id = identifier("event_id"), identifier("handoff_id")
    event_type = payload.get("type")
    if event_type not in ("qualified", "accepted"):
        raise ValueError("type must be qualified or accepted")
    try:
        occurred_at = parse_time(payload.get("occurred_at")).isoformat(timespec="microseconds")
    except ValueError as exc:
        raise ValueError(f"occurred_at: {exc}") from None
    if event_type == "qualified":
        return Event(event_id, handoff_id, event_type, occurred_at, identifier("account_id"), identifier("owner_id"))
    return Event(event_id, handoff_id, event_type, occurred_at, None, None)


def decode_event(body) -> Event:
    try:
        return parse_event(json.loads(body))
    except RecursionError:
        raise ValueError("JSON nesting is too deep") from None


def store_event(database: sqlite3.Connection, event: Event) -> str:
    """Commit one event before acknowledging it so that retrying is safe."""
    with database:
        inserted = database.execute(
            "INSERT INTO handoff_events (event_id, handoff_id, event_type, occurred_at, account_id, owner_id) "
            "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(event_id) DO NOTHING",
            event,
        ).rowcount
        if inserted:
            return "stored"
        existing = database.execute(
            "SELECT event_id, handoff_id, event_type, occurred_at, account_id, owner_id "
            "FROM handoff_events WHERE event_id = ?",
            (event.event_id,),
        ).fetchone()
        if existing != event:
            raise EventConflict(f"event_id {event.event_id!r} already has different details")
    return "duplicate"


def replay(database: sqlite3.Connection, path: str) -> int:
    counters = {"stored": 0, "duplicate": 0, "rejected": 0}
    with open(path, "rb") as source:
        for line_number, raw_line in enumerate(source, 1):
            try:
                line = raw_line.decode("utf-8-sig" if line_number == 1 else "utf-8")
                if not line.strip():
                    continue
                event = decode_event(line)
                counters[store_event(database, event)] += 1
            except ValueError as exc:
                counters["rejected"] += 1
                print(f"Line {line_number}: {exc}")
    print(f"Replay | stored: {counters['stored']} | duplicates: {counters['duplicate']} | rejected: {counters['rejected']}")
    return counters["rejected"]


def report_queue(database: sqlite3.Connection, as_of: datetime, sla_hours: int) -> None:
    rows = []
    overdue = 0
    for handoff, account, owner, qualified_at in database.execute(
        OPEN_HANDOFFS, {"as_of": as_of.isoformat(timespec="microseconds")}
    ):
        age_hours = (as_of - datetime.fromisoformat(qualified_at)).total_seconds() / 3600
        past_sla = age_hours >= sla_hours
        overdue += past_sla
        rows.append((handoff, account, owner, f"{age_hours:.1f}", "OVERDUE" if past_sla else "WAITING"))
    print(f"Queue at {as_of.isoformat()} | open: {len(rows)} | overdue: {overdue} (target: {sla_hours} h)")
    if rows:
        print(format_table(("Handoff", "Account", "Owner", "Hours", "Status"), rows, left=(0, 1, 2, 4)))


def make_handler(database: sqlite3.Connection):
    class HandoffHandler(BaseHTTPRequestHandler):
        timeout = 5

        def reply(self, status, payload, retry_after=None):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            if retry_after is not None:
                self.send_header("Retry-After", retry_after)
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if self.path != "/events":
                self.reply(404, {"error": "use POST /events"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = 0
            if length <= 0:
                self.reply(400, {"error": "expected a request body with a valid Content-Length"})
                return
            if length > MAX_BODY_BYTES:
                self.reply(413, {"error": "request body exceeds 64 KiB"})
                return
            try:
                body = self.rfile.read(length)
                if len(body) != length:
                    raise ValueError("incomplete request body")
                result = store_event(database, decode_event(body))
            except EventConflict as exc:
                self.reply(409, {"error": str(exc)})
            except ValueError as exc:
                self.reply(400, {"error": str(exc)})
            except sqlite3.OperationalError as exc:
                self.log_error("database write failed: %s", exc)
                self.reply(503, {"error": "database write failed"}, retry_after="3")
            else:
                self.reply(201 if result == "stored" else 200, {"result": result})

    return HandoffHandler


def add_arguments(parser):
    subcommands = parser.add_subparsers(dest="action", required=True)
    load = subcommands.add_parser("replay", help="load a JSON Lines file and print the queue")
    load.add_argument("file", help="one event object per line")
    load.add_argument("--db", default=":memory:", help="SQLite file (default: in-memory replay)")
    queue = subcommands.add_parser("queue", help="print outstanding handoffs from a saved SQLite file")
    queue.add_argument("--db", required=True, help="SQLite file written by replay or serve")
    for report in (load, queue):
        report.add_argument("--as-of", help="time-zone-aware ISO 8601 cut-off (default: now)")
        report.add_argument("--sla-hours", type=int, default=24, help="hours until a handoff is overdue (default: 24)")
    serve = subcommands.add_parser("serve", help="receive demo webhooks on the local machine")
    serve.add_argument("--db", required=True, help="SQLite file for incoming events")
    serve.add_argument("--port", type=int, default=8765, help="loopback port (default: 8765)")


def run(args):
    if args.action == "serve":
        if not 1 <= args.port <= 65535:
            raise ValueError("--port must be between 1 and 65535")
    else:
        as_of = parse_time(args.as_of) if args.as_of is not None else datetime.now(timezone.utc)
        if args.sla_hours <= 0:
            raise ValueError("--sla-hours must be positive")

    try:
        if args.action == "queue":
            location = Path(args.db).resolve().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(location, uri=True, timeout=3)) as database:
                report_queue(database, as_of, args.sla_hours)
            return 0

        with closing(sqlite3.connect(args.db, timeout=3)) as database:
            database.executescript(SCHEMA)
            if args.action == "replay":
                rejected = replay(database, args.file)
                report_queue(database, as_of, args.sla_hours)
                return 1 if rejected else 0

            with HTTPServer(("127.0.0.1", args.port), make_handler(database)) as server:
                print(f"Listening on http://127.0.0.1:{args.port}/events", flush=True)
                try:
                    server.serve_forever()
                except KeyboardInterrupt:
                    return 0
    except sqlite3.Error as exc:
        raise ValueError(f"handoff database: {exc}") from None
