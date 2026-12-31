"""Score complete SUS responses without forgetting the reverse-keyed items."""

from __future__ import annotations

import random
from statistics import mean

from decisionlab.common import format_table, read_table

TOOL = {
    "name": "sus",
    "persona": "product",
    "title": "System Usability Scale scores",
    "summary": "Score ten-item SUS replies and show a mean with uncertainty",
    "doc": "docs/tools/sus.md",
}


def score(answers):
    if len(answers) != 10 or any(not isinstance(x, int) or x < 1 or x > 5 for x in answers):
        raise ValueError("need ten whole-number answers from 1 to 5")
    return 2.5 * sum((value - 1) if index % 2 == 0 else (5 - value)
                     for index, value in enumerate(answers))


def load_replies(path):
    header, rows, widths = read_table(path)
    required = {"respondent", *(f"q{i}" for i in range(1, 11))}
    if not required <= set(header):
        raise ValueError("CSV needs respondent and q1 through q10 columns")
    issues = [f"Line {line}: wrong number of CSV columns ({width} cells)" for line, width in widths]
    replies, seen = [], {}
    for line, cells in rows:
        record = dict(zip(header, cells))
        who = record["respondent"]
        if not who:
            issues.append(f"Line {line}: respondent is blank")
            continue
        if who in seen:
            raise ValueError(f"duplicate respondent {who!r} on lines {seen[who]} and {line}")
        seen[who] = line
        try:
            answers = [int(record[f"q{i}"]) for i in range(1, 11)]
            value = score(answers)
        except ValueError:
            issues.append(f"Line {line}: need ten whole-number answers from 1 to 5")
            continue
        replies.append((who, value))
    if not replies:
        raise ValueError("no usable complete replies" + ("\n" + "\n".join(issues) if issues else ""))
    return replies, issues


def mean_interval(values, draws=2000, seed=17):
    if len(values) < 2:
        raise ValueError("need at least two complete replies for an interval")
    rng = random.Random(seed)
    n = len(values)
    means = sorted(mean(values[rng.randrange(n)] for _ in range(n)) for _ in range(draws))
    return means[int(.025 * draws)], means[int(.975 * draws) - 1]


def grade(value):
    for minimum, label in ((78.9, "A"), (72.6, "B"), (62.7, "C"), (51.7, "D")):
        if value >= minimum:
            return label
    return "F"


def add_arguments(parser):
    parser.add_argument("file", help="CSV with respondent and q1 through q10")


def run(args):
    replies, issues = load_replies(args.file)
    print(f"Complete replies: {len(replies)} | Rejected rows: {len(issues)}")
    print(format_table(("Respondent", "SUS score"),
                       [(who, f"{value:.1f}") for who, value in replies], left=(0,)))
    values = [value for _, value in replies]
    centre = mean(values)
    shown_mean = float(f"{centre:.1f}")
    print(f"Mean SUS: {shown_mean:.1f} | Broad grade: {grade(shown_mean)}")
    if len(values) > 1:
        low, high = mean_interval(values)
        print(f"95% bootstrap percentile interval for mean: {low:.1f} to {high:.1f}")
    else:
        print("Interval: need at least two complete replies")
    if len(values) < 10:
        print("Small sample: the mean and interval can shift sharply with more users.")
    for issue in issues:
        print(issue)
    return 1 if issues else 0
