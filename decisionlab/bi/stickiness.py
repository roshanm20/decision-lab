"""Count distinct active users from an events CSV with user and date columns.

Summing daily active users counts returning users more than once. Compute a
fresh distinct count over each of the 1, 7 and 30 calendar day windows.
"""

from __future__ import annotations

import csv
from datetime import date

TOOL = {
    "name": "stickiness",
    "persona": "bi",
    "title": "Active users and stickiness",
    "summary": "Counts distinct daily, weekly and monthly active users from an event log, with daily and weekly shares of the monthly audience.",
    "doc": "docs/tools/stickiness.md",
}

WINDOWS = (("DAU", 1), ("WAU", 7), ("MAU", 30))


def parse_date(value: str) -> date:
    try:
        day = date.fromisoformat(value)
        if day.isoformat() == value:
            return day
    except ValueError:
        pass
    raise ValueError(f"expected a YYYY-MM-DD date, got {value!r}")


def read_events(path):
    events, problems = [], []
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.reader(file, strict=True)
        try:
            header = next(reader, [])
            if header.count("user") != 1 or header.count("date") != 1:
                raise ValueError("CSV must have exactly one user column and one date column")
            user_index, date_index = header.index("user"), header.index("date")

            for row in reader:
                if not row:
                    continue
                if len(row) != len(header):
                    problems.append(f"line {reader.line_num}: wrong number of columns, skipped")
                    continue
                user = row[user_index].strip()
                if not user:
                    problems.append(f"line {reader.line_num}: blank user, skipped")
                    continue
                try:
                    event_day = parse_date(row[date_index].strip())
                except ValueError as exc:
                    problems.append(f"line {reader.line_num}: {exc}, skipped")
                    continue
                events.append((user, event_day))
        except csv.Error as exc:
            raise ValueError(f"line {reader.line_num}: invalid CSV ({exc})") from exc
    return events, problems


def active_counts(events, as_of: date) -> dict[str, int]:
    """Count each user once per window, ignoring events after the report date."""
    users = {label: set() for label, _ in WINDOWS}
    for user, event_day in events:
        age = (as_of - event_day).days
        for label, days in WINDOWS:
            if 0 <= age < days:
                users[label].add(user)
    return {label: len(active) for label, active in users.items()}


def add_arguments(parser):
    parser.add_argument("file", help="events CSV with user and date columns")
    parser.add_argument("--as-of", metavar="YYYY-MM-DD", help="report date (default: latest valid event date)")


def run(args):
    as_of = parse_date(args.as_of) if args.as_of is not None else None
    events, problems = read_events(args.file)
    if problems:
        print("Data problems:")
        for problem in problems:
            print(f"  {problem}")
        print()

    if not events:
        raise ValueError("no valid events in the CSV")
    if as_of is None:
        as_of = max(event_day for _, event_day in events)
    counts = active_counts(events, as_of)

    print(f"Active users through {as_of.isoformat()} (inclusive)")
    for label, days in WINDOWS:
        unit = "day" if days == 1 else "days"
        print(f"  {label} ({days} {unit}): {counts[label]:,}")

    monthly = counts["MAU"]
    for label in ("DAU", "WAU"):
        ratio = f"{counts[label] / monthly:.1%}" if monthly else "undefined (no monthly active users)"
        print(f"  {label} / MAU: {ratio}")
