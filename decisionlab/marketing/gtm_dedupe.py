"""Plan CRM account merges without silently merging lookalike companies."""

from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urlsplit

from decisionlab.common import format_table, read_table


TOOL = {
    "name": "gtm-dedupe",
    "summary": "Plan safe account merges and flag lookalikes for review",
    "persona": "marketing",
    "doc": "docs/tools/gtm-dedupe.md",
}

REQUIRED = {"record_id", "company_name", "created_at", "owner"}
OPTIONAL = {"domain", "email"}
PERSONAL = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "yahoo.com",
            "icloud.com", "aol.com", "proton.me", "protonmail.com"}
SUFFIXES = {"gmbh", "ug", "bv", "b.v", "ltd", "limited", "inc", "incorporated",
            "llc", "pvt", "private", "co", "corp", "corporation"}
HOST = re.compile(r"^(?=.{1,253}$)[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+$")


def normalise_domain(value: str) -> str:
    """Keep subdomains separate; strip only scheme, path and leading www."""
    value = value.strip()
    if not value:
        return ""
    parsed = urlsplit(value if "://" in value else "//" + value)
    host = (parsed.hostname or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        raise ValueError(f"invalid domain {value!r}") from None
    if parsed.username or parsed.password or parsed.port or not HOST.fullmatch(host):
        raise ValueError(f"invalid domain {value!r}")
    return host


def normalise_name(value: str) -> str:
    folded = unicodedata.normalize("NFC", value).casefold()
    words = re.findall(r"[^\W_]+", re.sub(r"\bb\.v\.", "bv", folded))
    while words and words[-1] in SUFFIXES:
        words.pop()
    return " ".join(words)


def parse_record(row: dict) -> dict:
    if not isinstance(row, dict):
        raise ValueError("expected an object")
    for field in REQUIRED | OPTIONAL:
        if field in row and not isinstance(row[field], str):
            raise ValueError(f"{field} must be text")
    for field in ("record_id", "company_name", "created_at"):
        if not row.get(field, "").strip():
            raise ValueError(f"{field} is required")
    try:
        created = date.fromisoformat(row["created_at"].strip())
        if created.isoformat() != row["created_at"].strip():
            raise ValueError()
    except ValueError:
        raise ValueError("created_at must be YYYY-MM-DD") from None
    name = normalise_name(row["company_name"])
    if not name:
        raise ValueError("company_name needs letters or digits")
    domain = normalise_domain(row.get("domain", ""))
    email = row.get("email", "").strip().lower()
    email_domain = ""
    if email:
        if (email.count("@") != 1 or not all(email.split("@")) or
                re.search(r"\s|[/\\?#:]", email)):
            raise ValueError("email must be a valid address")
        email_domain = normalise_domain(email.split("@")[1])
    if domain in PERSONAL:
        domain = ""
    if email_domain in PERSONAL:
        email_domain = ""
    if domain and email_domain and domain != email_domain:
        raise ValueError("domain and business email domain disagree; review source record")
    return {
        "record_id": row["record_id"].strip(), "company_name": row["company_name"].strip(),
        "name_key": name, "domain": domain or email_domain, "created_at": created.isoformat(),
        "owner": row.get("owner", "").strip(), "personal_email": bool(email and not email_domain),
    }


def read_records(path: str) -> tuple[list[dict], list[str]]:
    records, issues = [], []
    source = Path(path)
    if source.suffix.lower() == ".csv":
        header, rows, bad_widths = read_table(source)
        if not REQUIRED <= set(header) or not OPTIONAL & set(header):
            raise ValueError("CSV needs record_id, company_name, created_at, owner and domain or email headers")
        issues.extend(f"Line {line}: wrong number of CSV columns ({width} cells)"
                      for line, width in bad_widths)
        for line, cells in rows:
            try:
                records.append(parse_record(dict(zip(header, cells))))
            except ValueError as exc:
                issues.append(f"Line {line}: {exc}")
    elif source.suffix.lower() == ".jsonl":
        with source.open("rb") as stream:
            for line, raw in enumerate(stream, 1):
                if not raw.strip():
                    continue
                try:
                    decoded = raw.decode("utf-8-sig" if line == 1 else "utf-8")
                    records.append(parse_record(json.loads(decoded)))
                except (ValueError, UnicodeDecodeError) as exc:
                    issues.append(f"Line {line}: {exc}")
    else:
        raise ValueError("input must end in .csv or .jsonl")
    ids = [r["record_id"] for r in records]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate record_id in input; fix IDs before planning merges")
    return records, issues


def plan(records: list[dict]) -> dict:
    by_domain = defaultdict(list)
    for record in records:
        key = (record["domain"], record["name_key"]) if record["domain"] else ("", record["record_id"])
        by_domain[key].append(record)
    groups = []
    for members in by_domain.values():
        members = sorted(members, key=lambda r: (r["created_at"], r["record_id"]))
        canonical = members[0]
        owner = next((r["owner"] for r in members if r["owner"]), "")
        groups.append({
            "keep": canonical["record_id"], "owner": owner,
            "merge": [r["record_id"] for r in members[1:]],
            "domain": canonical["domain"], "name": canonical["company_name"],
            "reason": "exact business domain and normalised name" if len(members) > 1 else "single record",
            "name_key": canonical["name_key"], "personal_email": any(r["personal_email"] for r in members),
        })
    groups.sort(key=lambda g: g["keep"])
    reviews = []
    reviewed = set()
    for i, left in enumerate(groups):
        for right in groups[i + 1:]:
            score = SequenceMatcher(None, left["name_key"], right["name_key"]).ratio()
            same_domain = bool(left["domain"] and left["domain"] == right["domain"])
            if same_domain or score >= 0.86:
                reason = ("shared domain, different names" if left["domain"] and
                          left["domain"] == right["domain"] else
                          "similar names, different or missing domains")
                reviews.append({"left": left["keep"], "left_name": left["name"],
                                "left_domain": left["domain"], "right": right["keep"],
                                "right_name": right["name"], "right_domain": right["domain"],
                                "reason": reason,
                                "similarity": round(score, 2)})
                reviewed.update((left["keep"], right["keep"]))
    def public(g):
        return {k: v for k, v in g.items() if k != "name_key"}
    return {
        "auto_merge": [public(g) for g in groups if g["merge"]],
        "needs_review": reviews,
        "distinct": [public(g) for g in groups if not g["merge"] and g["keep"] not in reviewed],
        "records": sorted(records, key=lambda r: r["record_id"]),
        "issues": [],
    }


def add_arguments(parser):
    parser.add_argument("file", help="CSV or JSONL account export")
    parser.add_argument("--json", action="store_true", help="print the audit plan as JSON")


def run(args):
    records, issues = read_records(args.file)
    result = plan(records)
    result["issues"] = issues
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"Accounts: {len(records)} | auto-merge groups: {len(result['auto_merge'])} | "
              f"review pairs: {len(result['needs_review'])} | distinct: {len(result['distinct'])} | "
              f"rejected rows: {len(issues)}")
        if result["auto_merge"]:
            print("\nAuto-merge plan (no CRM changes made)")
            print(format_table(("Keep", "Owner", "Merge", "Domain"),
                               [(g["keep"], g["owner"], ", ".join(g["merge"]), g["domain"])
                                for g in result["auto_merge"]], left=(0, 1, 2, 3)))
        if result["needs_review"]:
            print("\nNeeds review")
            print(format_table(("Left", "Right", "Reason"),
                               [(r["left"], r["right"], r["reason"]) for r in result["needs_review"]],
                               left=(0, 1, 2)))
        for issue in issues:
            print(issue)
    return 1 if issues else 0
