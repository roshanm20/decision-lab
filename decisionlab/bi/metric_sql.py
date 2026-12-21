"""Generate a checked rate query so teams do not redefine one metric in each report."""

from __future__ import annotations

import math
import json
import re
import sys
from pathlib import Path


TOOL = {
    "name": "metric-sql",
    "persona": "bi",
    "title": "One rate definition for two SQL engines",
    "summary": "Lint a YAML rate definition and generate PostgreSQL or BigQuery SQL",
    "doc": "docs/tools/metric-sql.md",
}

IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
TIMEZONE = re.compile(r"^[A-Za-z][A-Za-z0-9_+/-]*$")
GRAINS = {"all", "day", "week", "month"}


def yaml_scalar(raw, line):
    if raw in ("true", "false", "null"):
        return {"true": True, "false": False, "null": None}[raw]
    if raw.startswith('"'):
        try:
            value = json.loads(raw)
        except json.JSONDecodeError:
            raise ValueError(f"line {line}: invalid quoted text") from None
        if not isinstance(value, str):
            raise ValueError(f"line {line}: expected text")
        return value
    if raw.startswith("'"):
        if len(raw) < 2 or not raw.endswith("'"):
            raise ValueError(f"line {line}: invalid quoted text")
        return raw[1:-1].replace("''", "'")
    if raw.startswith(("!", "&", "*", "{", "[", "|", ">")):
        raise ValueError(f"line {line}: unsupported YAML syntax")
    if "#" in raw:
        raise ValueError(f"line {line}: inline comments are not supported; use a full comment line")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def read_spec(path):
    """Read the documented mapping/list YAML subset without executable tags or aliases."""
    lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    spec, parent, last_item = {}, None, None
    for line_number, text in enumerate(lines, 1):
        if not text.strip() or text.lstrip().startswith("#"):
            continue
        if "\t" in text or len(text) - len(text.lstrip(" ")) not in (0, 2, 4):
            raise ValueError(f"line {line_number}: expected 0, 2 or 4 spaces of indentation")
        indent = len(text) - len(text.lstrip(" "))
        body = text.strip()
        if indent == 2 and body.startswith("- "):
            if parent != "filters" or not isinstance(spec[parent], list):
                raise ValueError(f"line {line_number}: list item only allowed under filters")
            last_item = {}
            spec[parent].append(last_item)
            body = body[2:]
            target = last_item
        elif indent == 4:
            if parent != "filters" or last_item is None:
                raise ValueError(f"line {line_number}: unexpected nested field")
            target = last_item
        elif indent == 2:
            if parent not in ("numerator", "denominator"):
                raise ValueError(f"line {line_number}: unexpected nested field")
            target = spec[parent]
        else:
            target, parent, last_item = spec, None, None
        if ":" not in body:
            raise ValueError(f"line {line_number}: expected key: value")
        key, raw = body.split(":", 1)
        if not IDENT.fullmatch(key):
            raise ValueError(f"line {line_number}: invalid key {key!r}")
        if key in target:
            raise ValueError(f"line {line_number}: duplicate key {key!r}")
        raw = raw.strip()
        if indent == 0 and not raw:
            if key not in ("numerator", "denominator", "filters"):
                raise ValueError(f"line {line_number}: nested fields only allowed for conditions and filters")
            target[key] = [] if key == "filters" else {}
            parent = key
        elif not raw:
            raise ValueError(f"line {line_number}: value is required")
        else:
            target[key] = yaml_scalar(raw, line_number)
    return spec


def identifier(value, dialect):
    if not isinstance(value, str) or not value or any(not IDENT.fullmatch(p) for p in value.split(".")):
        raise ValueError(f"invalid SQL identifier {value!r}; use letters, digits and underscores")
    quote = '"' if dialect == "postgres" else "`"
    return ".".join(quote + p + quote for p in value.split("."))


def literal(value, dialect):
    if value is None:
        raise ValueError("use not_null: false instead of equals: null")
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, int) and not isinstance(value, bool):
        if not -(2 ** 63) <= value < 2 ** 63:
            raise ValueError("filter integer must fit signed 64-bit range")
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("filter numbers must be finite")
        return str(value)
    if isinstance(value, str):
        if any(ord(char) < 32 for char in value):
            raise ValueError("filter text cannot contain control characters")
        if dialect == "bigquery":
            return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"
        if "\\" in value:
            return "E'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"
        return "'" + value.replace("'", "''") + "'"
    raise ValueError("filter values must be text, number or boolean")


def condition(raw, dialect, label):
    if not isinstance(raw, dict) or set(raw) not in ({"column", "equals"}, {"column", "not_null"}):
        raise ValueError(f"{label} needs column and exactly one of equals or not_null")
    column = identifier(raw["column"], dialect)
    if "equals" in raw:
        return f"{column} = {literal(raw['equals'], dialect)}"
    if not isinstance(raw["not_null"], bool):
        raise ValueError(f"{label}.not_null must be true or false")
    return f"{column} IS {'NOT ' if raw['not_null'] else ''}NULL"


def validate(spec):
    if not isinstance(spec, dict):
        raise ValueError("YAML must contain one metric mapping")
    required = {"name", "table", "entity", "grain", "numerator", "denominator"}
    missing = required - set(spec)
    if missing:
        raise ValueError("missing fields: " + ", ".join(sorted(missing)))
    allowed = required | {"time_column", "timezone", "null_policy", "filters"}
    extra = set(spec) - allowed
    if extra:
        raise ValueError("unknown fields: " + ", ".join(sorted(extra)))
    if not isinstance(spec["grain"], str) or spec["grain"] not in GRAINS:
        raise ValueError("grain must be all, day, week or month")
    if not isinstance(spec["name"], str) or not IDENT.fullmatch(spec["name"]):
        raise ValueError("name must be one SQL identifier")
    if spec["grain"] != "all" and "time_column" not in spec:
        raise ValueError("time_column is required for a time grain")
    if "timezone" in spec and (not isinstance(spec["timezone"], str) or
                               not TIMEZONE.fullmatch(spec["timezone"])):
        raise ValueError("timezone must be a safe IANA time zone name")
    if "null_policy" in spec and spec["null_policy"] != "exclude":
        raise ValueError("null_policy must be exclude")
    if not isinstance(spec.get("filters", []), list):
        raise ValueError("filters must be a list")
    warnings = []
    if spec["grain"] != "all" and "timezone" not in spec:
        warnings.append("timezone missing; generated SQL uses UTC")
    if "null_policy" not in spec:
        warnings.append("null_policy missing; null entity IDs are excluded by COUNT DISTINCT")
    return warnings


def generate(spec, dialect):
    warnings = validate(spec)
    if dialect not in ("postgres", "bigquery"):
        raise ValueError("dialect must be postgres or bigquery")
    name = identifier(spec["name"], dialect)
    table = identifier(spec["table"], dialect)
    entity = identifier(spec["entity"], dialect)
    denominator = condition(spec["denominator"], dialect, "denominator")
    numerator = condition(spec["numerator"], dialect, "numerator")
    filters = [condition(raw, dialect, f"filters[{i}]") for i, raw in enumerate(spec.get("filters", []))]
    if dialect == "postgres":
        num = f"COUNT(DISTINCT CASE WHEN ({denominator}) AND ({numerator}) THEN {entity} END)"
        den = f"COUNT(DISTINCT CASE WHEN {denominator} THEN {entity} END)"
        rate = f"{num}::numeric / NULLIF({den}, 0)"
    else:
        num = f"COUNT(DISTINCT IF(({denominator}) AND ({numerator}), {entity}, NULL))"
        den = f"COUNT(DISTINCT IF({denominator}, {entity}, NULL))"
        rate = f"SAFE_DIVIDE({num}, {den})"
    lines = ["SELECT"]
    grain = spec["grain"]
    if grain != "all":
        column = identifier(spec["time_column"], dialect)
        zone = literal(spec.get("timezone", "UTC"), dialect)
        if dialect == "postgres":
            bucket = f"date_trunc('{grain}', {column} AT TIME ZONE {zone})::date"
        else:
            date_expr = f"DATE({column}, {zone})"
            bucket = (date_expr if grain == "day" else
                      f"DATE_TRUNC({date_expr}, {'WEEK(MONDAY)' if grain == 'week' else 'MONTH'})")
        lines.append(f"  {bucket} AS period,")
    lines.append(f"  {rate} AS {name}")
    lines.append(f"FROM {table}")
    if filters:
        lines.append("WHERE " + " AND ".join(f"({f})" for f in filters))
    if grain != "all":
        lines += ["GROUP BY 1", "ORDER BY 1"]
    return "\n".join(lines) + ";", warnings


def add_arguments(parser):
    parser.add_argument("file", help="YAML metric definition")
    parser.add_argument("--dialect", choices=("postgres", "bigquery"), default="postgres")
    parser.add_argument("--lint", action="store_true", help="only check definition and report warnings")


def run(args):
    spec = read_spec(args.file)
    sql, warnings = generate(spec, args.dialect)
    if args.lint:
        print("PASS metric definition" if not warnings else "WARN metric definition")
    else:
        print(sql)
    for warning in warnings:
        print(f"WARN {warning}", file=sys.stdout if args.lint else sys.stderr)
    return 1 if args.lint and warnings else 0
