"""Compare channel credit so a budget decision does not depend on an unseen attribution rule."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import datetime, timezone

from decisionlab.common import format_table, read_table


TOOL = {
    "name": "attribution",
    "persona": "marketing",
    "title": "Compare four channel credit rules",
    "summary": "Compare first, last, linear and time-decay conversion credit",
    "doc": "docs/tools/attribution.md",
}
MODELS = ("first", "last", "linear", "time_decay")


def parse_time(value):
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError()
        return parsed.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise ValueError("time must be an ISO 8601 timestamp with a time zone in range") from None


def parse_touch(row, line):
    user = row["user"].strip()
    channel = row["channel"].strip()
    if not user or not channel:
        raise ValueError("user and channel are required")
    if row["converted"] not in ("0", "1"):
        raise ValueError("converted must be 0 or 1")
    return {"user": user, "channel": channel, "time": parse_time(row["time"]),
            "converted": row["converted"] == "1", "line": line}


def allocate(path, half_life_days):
    """Return channel credit for one path ending at a conversion."""
    if not path or not path[-1]["converted"]:
        raise ValueError("path must end at one conversion")
    if not math.isfinite(half_life_days) or half_life_days <= 0:
        raise ValueError("half-life days must be a positive finite number")
    weights = []
    end = path[-1]["time"]
    for touch in path:
        age_days = (end - touch["time"]).total_seconds() / 86400
        if age_days < 0:
            raise ValueError("touchpoint occurs after conversion")
        weights.append(2 ** (-age_days / half_life_days))
    total_weight = sum(weights)
    credit = defaultdict(lambda: {model: 0.0 for model in MODELS})
    for i, (touch, weight) in enumerate(zip(path, weights)):
        item = credit[touch["channel"]]
        item["first"] += 1.0 if i == 0 else 0.0
        item["last"] += 1.0 if i == len(path) - 1 else 0.0
        item["linear"] += 1 / len(path)
        item["time_decay"] += weight / total_weight
    return dict(credit)


def analyse(path, half_life_days):
    header, rows, width_issues = read_table(path)
    required = {"user", "time", "channel", "converted"}
    if not required <= set(header):
        raise ValueError("CSV needs user, time, channel and converted headers")
    issues = [f"Line {line}: wrong number of CSV columns ({width} cells)" for line, width in width_issues]
    by_user = defaultdict(list)
    invalid_users = set()
    unknown_user = False
    for line, cells in rows:
        row = dict(zip(header, cells))
        try:
            touch = parse_touch(row, line)
            by_user[touch["user"]].append(touch)
        except ValueError as exc:
            issues.append(f"Line {line}: {exc}")
            if row["user"]:
                invalid_users.add(row["user"])
            else:
                unknown_user = True
    if width_issues or unknown_user:
        issues.append("Attribution withheld: malformed rows or blank user IDs may hide touchpoints")
        return None, 0, 0, issues
    totals = defaultdict(lambda: {model: 0.0 for model in MODELS})
    conversions = 0
    unconverted = 0
    for user, touches in sorted(by_user.items()):
        if user in invalid_users:
            issues.append(f"User {user}: excluded because a touchpoint is invalid")
            continue
        touches.sort(key=lambda t: (t["time"], t["line"]))
        conversions_in_path = [i for i, t in enumerate(touches) if t["converted"]]
        if not conversions_in_path:
            unconverted += 1
            continue
        if len(conversions_in_path) != 1 or conversions_in_path[0] != len(touches) - 1:
            issues.append(f"User {user}: expected exactly one conversion on the last touchpoint")
            continue
        for channel, result in allocate(touches, half_life_days).items():
            for model in MODELS:
                totals[channel][model] += result[model]
        conversions += 1
    return dict(totals), conversions, unconverted, issues


def add_arguments(parser):
    parser.add_argument("file", help="CSV with user, time, channel and converted columns")
    parser.add_argument("--half-life-days", type=float, default=7.0,
                        help="time-decay half-life in days (default: 7)")


def run(args):
    if not math.isfinite(args.half_life_days) or args.half_life_days <= 0:
        raise ValueError("--half-life-days must be a positive finite number")
    totals, conversions, unconverted, issues = analyse(args.file, args.half_life_days)
    if totals is None:
        for issue in issues:
            print(issue)
        return 1
    print(f"Conversions: {conversions} | Unconverted users: {unconverted} | Issues: {len(issues)}")
    if totals:
        print(format_table(("Channel", "First", "Last", "Linear", "Time decay"),
                           [(channel, *(f"{totals[channel][model]:.3f}" for model in MODELS))
                            for channel in sorted(totals)], left=(0,)))
        spreads = {channel: max(values.values()) - min(values.values()) for channel, values in totals.items()}
        largest = min(spreads, key=lambda channel: (-spreads[channel], channel))
        print(f"Largest model disagreement: {largest} ({spreads[largest]:.3f} conversions)")
    for issue in issues:
        print(issue)
    return 1 if issues else 0
