"""Find UTM labels that split one campaign across several report rows."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from urllib.parse import parse_qsl, urlsplit

from decisionlab.common import format_table, read_table

TOOL = {
    "name": "utm-audit",
    "persona": "marketing",
    "title": "UTM tag audit",
    "summary": "Flag missing tags, casing splits and likely campaign typos before reporting",
    "doc": "docs/tools/utm-audit.md",
}

FIELDS = ("utm_source", "utm_medium", "utm_campaign")


def clean(value):
    return re.sub(r"[\s_-]+", "-", value.strip().lower()).strip("-")


def load_urls(path):
    header, rows, widths = read_table(path)
    if "url" not in header:
        raise ValueError("CSV needs a url column")
    issues = [f"Line {line}: wrong number of CSV columns ({width} cells)" for line, width in widths]
    records = []
    for line, cells in rows:
        url = dict(zip(header, cells))["url"]
        try:
            parsed = urlsplit(url)
            host = parsed.hostname
            port = parsed.port
        except ValueError:
            host = None
        if not host or parsed.scheme not in ("http", "https"):
            issues.append(f"Line {line}: expected an absolute HTTP or HTTPS URL")
            continue
        pairs = parse_qsl(parsed.query, keep_blank_values=True)
        tags = {}
        for key, value in pairs:
            if key in FIELDS:
                if key in tags:
                    issues.append(f"Line {line}: repeated {key}; choose one value before reporting")
                    break
                tags[key] = value
        else:
            records.append((line, tags))
    if not records:
        raise ValueError("no usable URLs" + ("\n" + "\n".join(issues) if issues else ""))
    return records, issues


def audit(records):
    findings = []
    campaigns = [(line, tags.get("utm_campaign", ""), clean(tags.get("utm_campaign", "")),
                  clean(tags.get("utm_source", "")), clean(tags.get("utm_medium", "")))
                 for line, tags in records]
    for line, tags in records:
        notes = []
        for field in FIELDS:
            raw = tags.get(field, "")
            if not clean(raw):
                notes.append(f"missing {field}")
            elif raw != clean(raw):
                notes.append(f"normalise {field}")
        campaign = clean(tags.get("utm_campaign", ""))
        source = clean(tags.get("utm_source", ""))
        medium = clean(tags.get("utm_medium", ""))
        close = sorted({other for other_line, other_raw, other, other_source, other_medium in campaigns
                        if other_line != line and other and campaign and source and medium and other != campaign
                        and other_source == source and other_medium == medium
                        and max(SequenceMatcher(None, campaign, other).ratio(),
                                SequenceMatcher(None, other, campaign).ratio()) >= 0.8})
        if close:
            notes.append("review campaign near " + ", ".join(close))
        findings.append((line, source or "(missing)", medium or "(missing)",
                         campaign or "(missing)", "; ".join(notes) or "ok"))
    return findings


def add_arguments(parser):
    parser.add_argument("file", help="CSV with a url column")


def run(args):
    records, issues = load_urls(args.file)
    findings = audit(records)
    print(f"URLs: {len(records)} | Flagged: {sum(row[-1] != 'ok' for row in findings)} | Rejected rows: {len(issues)}")
    print(format_table(("Line", "Clean source", "Clean medium", "Clean campaign", "Findings"),
                       findings, left=(1, 2, 3, 4)))
    for issue in issues:
        print(issue)
    return 1 if issues else 0
