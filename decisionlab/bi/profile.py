"""Check a CSV export for quality problems before using it in a report."""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from datetime import timedelta
from statistics import quantiles

from decisionlab.common import format_table, parse_date

TOOL = {
    "name": "profile",
    "persona": "bi",
    "title": "Five checks before trusting a CSV",
    "summary": "Checks row counts, blank cells, duplicate keys, missing dates and unusual numeric values before a CSV feeds a report.",
    "doc": "docs/tools/profile.md",
}


def read_table(path):
    rows, problems = [], []
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.reader(file, strict=True)
        try:
            header = [name.strip() for name in next(reader, [])]
            if not header or "" in header or len(set(header)) != len(header):
                raise ValueError("CSV needs a header with non-blank, unique column names")

            while True:
                line = reader.line_num + 1
                cells = next(reader, None)
                if cells is None:
                    break
                if not cells:
                    continue
                if len(cells) != len(header):
                    problems.append((line, len(cells)))
                    continue
                rows.append((line, [cell.strip() for cell in cells]))
        except csv.Error as exc:
            raise ValueError(f"line {reader.line_num}: invalid CSV ({exc})") from exc
    return header, rows, problems


def status(label, warning, detail):
    print(f"{'WARN' if warning else 'PASS'} {label}: {detail}")


def report_nulls(header, rows):
    if not rows:
        status("Nulls", True, "no rows to check")
        return

    counts = [sum(not cells[index] for _, cells in rows) for index in range(len(header))]
    status("Nulls", any(counts), f"blank cells = {sum(counts):,}")
    table = [(name, f"{count:,}", f"{count / len(rows):.1%}") for name, count in zip(header, counts)]
    print(format_table(("Column", "Blank", "Null rate"), table, left=(0,)))


def report_keys(rows, indexes):
    if not rows:
        status("Duplicate keys", True, "no rows to check")
        return

    groups = defaultdict(list)
    blanks = []
    for line, cells in rows:
        key = tuple(cells[index] for index in indexes)
        if not all(key):
            blanks.append(line)
            continue
        groups[key].append(line)

    duplicates = [lines for lines in groups.values() if len(lines) > 1]
    repeats = sum(len(lines) - 1 for lines in duplicates)
    status("Duplicate keys", repeats or blanks,
           f"repeated keys = {len(duplicates):,}, extra rows = {repeats:,}, blank keys = {len(blanks):,}")
    for lines in duplicates:
        print(f"  same key on lines {', '.join(map(str, lines))}")
    for line in blanks:
        print(f"  line {line}: key has a blank component")


def missing_ranges(days):
    """Return the inclusive ranges absent between the first and last date."""
    ordered = sorted(set(days))
    one_day = timedelta(days=1)
    return [(left + one_day, right - one_day) for left, right in zip(ordered, ordered[1:])
            if right - left > one_day]


def report_dates(rows, index, name):
    days, invalid = [], []
    for line, cells in rows:
        try:
            days.append(parse_date(cells[index]))
        except ValueError:
            invalid.append(line)

    gaps = missing_ranges(days)
    missing = sum((end - start).days + 1 for start, end in gaps)
    if len(set(days)) < 2:
        status(f"Date gaps ({name})", True, "need at least two distinct valid dates")
    else:
        status(f"Date gaps ({name})", missing or invalid,
               f"{min(days)} to {max(days)}, missing days = {missing:,}, invalid dates = {len(invalid):,}")
    for start, end in gaps:
        print(f"  {start}" if start == end else f"  {start} to {end}")
    for line in invalid:
        print(f"  line {line}: expected a YYYY-MM-DD date in {name}")


def outlier_fences(values):
    """Use linearly interpolated quartiles over the observed range."""
    q1, _, q3 = quantiles(values, method="inclusive")
    spread = q3 - q1
    return q1 - 1.5 * spread, q3 + 1.5 * spread


def report_extremes(rows, index, name):
    values, invalid = [], []
    for line, cells in rows:
        text = cells[index]
        if not text:
            continue
        try:
            value = float(text)
        except ValueError:
            invalid.append(line)
            continue
        if not math.isfinite(value):
            invalid.append(line)
            continue
        values.append((line, value))

    label = f"Extreme values ({name})"
    if len(values) < 4:
        status(label, True, f"need at least 4 finite values, found {len(values):,}")
    else:
        lower, upper = outlier_fences([value for _, value in values])
        if not all(map(math.isfinite, (lower, upper))):
            status(label, True, "could not calculate finite fences at this numeric scale")
        else:
            outliers = [(line, value) for line, value in values if value < lower or value > upper]
            status(label, outliers or invalid,
                   f"outside [{lower:.6g}, {upper:.6g}] = {len(outliers):,}, invalid numbers = {len(invalid):,}")
            for line, value in outliers:
                print(f"  line {line}: {value:.6g}")
    for line in invalid:
        print(f"  line {line}: expected a finite number in {name}")


def add_arguments(parser):
    parser.add_argument("file", help="CSV export to profile")
    parser.add_argument("--key", action="append", default=[], metavar="COLUMN",
                        help="primary key column, repeat for a composite key")
    parser.add_argument("--date", metavar="COLUMN", help="date column expected to cover consecutive calendar days")
    parser.add_argument("--numeric", action="append", default=[], metavar="COLUMN",
                        help="numeric column to check for outliers, repeat for more columns")


def run(args):
    header, rows, problems = read_table(args.file)
    columns = {name: index for index, name in enumerate(header)}
    selected = args.key + ([args.date] if args.date is not None else []) + args.numeric
    unknown = sorted(set(selected) - columns.keys())
    if unknown:
        raise ValueError(f"columns not found: {', '.join(unknown)}")
    if len(set(args.key)) != len(args.key) or len(set(args.numeric)) != len(args.numeric):
        raise ValueError("list each --key or --numeric column only once per option")

    status("Rows", not rows or problems, f"{len(rows):,} usable, {len(problems):,} malformed")
    for line, width in problems:
        print(f"  line {line}: expected {len(header)} cells, found {width}, skipped")
    report_nulls(header, rows)
    if args.key:
        report_keys(rows, [columns[name] for name in args.key])
    else:
        status("Duplicate keys", True, "not checked without --key")
    if args.date is not None:
        report_dates(rows, columns[args.date], args.date)
    else:
        status("Date gaps", True, "not checked without --date")
    if not args.numeric:
        status("Extreme values", True, "not checked without --numeric")
    for name in args.numeric:
        report_extremes(rows, columns[name], name)
