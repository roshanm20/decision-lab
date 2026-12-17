"""Flag key results that lack a measurable change or read like a task."""

from __future__ import annotations

import re

from decisionlab.common import read_table

TOOL = {
    "name": "okr-lint",
    "persona": "product",
    "title": "Check objectives and key results",
    "summary": "Flags key results with missing baselines, missing numeric targets, or wording that reads like a task.",
    "doc": "docs/tools/okr-lint.md",
}

COLUMNS = ("objective", "key_result", "baseline", "target")
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)%?")
TASK_OPENING = re.compile(
    r"^(?:build|create|deploy|implement|launch|publish|release|roll\s+out|set\s+up|ship|write)\b",
    re.IGNORECASE,
)


def lint_result(objective: str, key_result: str, baseline: str, target: str) -> list[str]:
    warnings = []
    if not objective:
        warnings.append("Add an objective for this key result.")
    if not key_result:
        warnings.append("Describe the key result and name the metric.")

    numeric_baseline = NUMBER.fullmatch(baseline)
    numeric_target = NUMBER.fullmatch(target)
    if not numeric_baseline:
        warnings.append("Enter a numeric baseline in the baseline column.")
    if not numeric_target:
        warnings.append("Enter a numeric target in the target column.")
    if numeric_baseline and numeric_target and baseline.endswith("%") != target.endswith("%"):
        warnings.append("Use the same percent notation for baseline and target.")

    opening = TASK_OPENING.match(key_result)
    if opening:
        verb = " ".join(opening.group().lower().split())
        warnings.append(f"Starts with '{verb}'. Check that this measures an outcome.")
    return warnings


def add_arguments(parser):
    parser.add_argument("file", help="CSV with objective, key_result, baseline and target columns")
    parser.add_argument("--strict", action="store_true", help="return exit code 1 if any row needs review")


def run(args):
    header, rows, malformed = read_table(args.file)
    missing = [name for name in COLUMNS if name not in header]
    if missing:
        raise ValueError(f"missing columns: {', '.join(missing)}")
    if not rows and not malformed:
        raise ValueError("the CSV has no key result rows")

    indexes = [header.index(name) for name in COLUMNS]
    findings = []
    for line, cells in rows:
        objective, key_result, baseline, target = (cells[index] for index in indexes)
        warnings = lint_result(objective, key_result, baseline, target)
        if warnings:
            label = " / ".join(text for text in (objective, key_result) if text) or "Untitled key result"
            findings.append((line, " ".join(label.split()), warnings))

    print(f"OKR check | passed: {len(rows) - len(findings)} | review: {len(findings)} | skipped: {len(malformed)}")
    entries = findings + [
        (line, "Malformed row (skipped)", [f"Expected {len(header)} cells, found {width}."])
        for line, width in malformed
    ]
    for line, label, warnings in sorted(entries):
        print(f"\nLine {line} | {label}")
        for warning in warnings:
            print(f"  - {warning}")

    return 1 if args.strict and entries else 0
