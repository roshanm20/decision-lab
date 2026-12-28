"""Flag unusual KPI days without treating a normal weekday pattern as a failure."""

from __future__ import annotations

import math
from collections import defaultdict
from statistics import median

from decisionlab.common import format_table, parse_date, read_table


TOOL = {
    "name": "anomaly",
    "persona": "bi",
    "title": "Unusual KPI days after weekday adjustment",
    "summary": "Flag unusual daily values with weekday medians and a robust score",
    "doc": "docs/tools/anomaly.md",
}


def load_days(path):
    header, rows, bad_widths = read_table(path)
    if not {"date", "value"} <= set(header):
        raise ValueError("CSV needs date and value columns")
    issues = [f"Line {line}: wrong number of CSV columns ({width} cells)"
              for line, width in bad_widths]
    seen, days = {}, []
    for line, cells in rows:
        record = dict(zip(header, cells))
        try:
            day = parse_date(record["date"])
            value = float(record["value"])
            if not math.isfinite(value) or abs(value) >= 1e12:
                raise ValueError("value must be finite and below 1 trillion in magnitude")
        except ValueError as exc:
            issues.append(f"Line {line}: {exc}")
            continue
        if day in seen:
            raise ValueError(f"duplicate date {day} on lines {seen[day]} and {line}; fix the daily grain")
        seen[day] = line
        days.append((day, value))
    if not days:
        detail = "\n".join(issues)
        raise ValueError("no usable date,value rows" + ("\n" + detail if detail else ""))
    return sorted(days), issues


def score_days(days, threshold=3.5):
    if not math.isfinite(threshold) or threshold <= 0:
        raise ValueError("threshold must be a positive finite number")
    groups = defaultdict(list)
    for day, value in days:
        groups[day.weekday()].append(value)
    short = [name for number, name in enumerate(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"))
             if number in groups and len(groups[number]) < 4]
    if short:
        raise ValueError("need at least four observations for each observed weekday; too few for " + ", ".join(short))
    baselines = {weekday: median(values) for weekday, values in groups.items()}
    residuals = [value - baselines[day.weekday()] for day, value in days]
    centre = median(residuals)
    mad = median(abs(residual - centre) for residual in residuals)
    results = []
    for (day, value), residual in zip(days, residuals):
        deviation = residual - centre
        score = None if mad == 0 else 0.6745 * deviation / mad
        flagged = deviation != 0 if mad == 0 else abs(score) > threshold
        if flagged:
            results.append((day, value, baselines[day.weekday()], deviation, score))
    expected_days = (days[-1][0] - days[0][0]).days + 1
    missing = expected_days - len(days)
    return results, baselines, centre, mad, missing


def add_arguments(parser):
    parser.add_argument("file", help="CSV with date and value columns")
    parser.add_argument("--threshold", type=float, default=3.5,
                        help="absolute modified z-score to flag (default: 3.5)")


def run(args):
    days, issues = load_days(args.file)
    try:
        flagged, baselines, centre, mad, missing = score_days(days, args.threshold)
    except ValueError:
        for issue in issues:
            print(issue)
        raise
    print(f"Days: {len(days)} | Flagged: {len(flagged)} | Missing dates: {missing} | Rejected rows: {len(issues)}")
    print(f"Residual median: {centre:.6g} | MAD: {mad:.6g} | Threshold: {args.threshold:g}")
    if mad == 0:
        print("MAD is zero; no robust z-score exists. Any deviation from the constant adjusted baseline is flagged.")
    if flagged:
        print(format_table(("Date", "Day", "Value", "Weekday median", "Deviation", "Robust z"),
                           [(str(day), day.strftime("%a"), str(value), str(baseline),
                             f"{deviation:+.6g}", f"{score:+.6g}" if score is not None else "n/a")
                            for day, value, baseline, deviation, score in flagged], left=(0, 1)))
    else:
        print("No unusual days at this threshold.")
    for issue in issues:
        print(issue)
    return 1 if issues else 0
