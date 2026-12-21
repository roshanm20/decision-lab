from pathlib import Path
import sqlite3

import pytest

from decisionlab.bi.metric_sql import generate, read_spec
from decisionlab.cli import main


FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "metric_activation.yaml"


def metric(**changes):
    return {"name": "activation_rate", "table": "analytics.signup_events", "entity": "user_id",
            "grain": "day", "time_column": "occurred_at", "timezone": "UTC",
            "null_policy": "exclude", "denominator": {"column": "eligible", "equals": True},
            "numerator": {"column": "activated", "equals": True},
            "filters": [{"column": "is_test", "equals": False}], **changes}


def test_postgres_counts_eligible_activated_users_and_guards_zero():
    sql, warnings = generate(metric(), "postgres")
    assert warnings == []
    assert 'COUNT(DISTINCT CASE WHEN ("eligible" = TRUE) AND ("activated" = TRUE) THEN "user_id" END)' in sql
    assert 'COUNT(DISTINCT CASE WHEN "eligible" = TRUE THEN "user_id" END)' in sql
    assert "::numeric / NULLIF(" in sql
    assert 'WHERE ("is_test" = FALSE)' in sql
    # Hand-worked rows: 3 eligible user IDs, 2 activated, one duplicate event.
    rows = [("u1", True, True), ("u1", True, True), ("u2", True, True),
            ("u3", True, False), ("u4", False, True)]
    eligible = {user for user, allowed, _ in rows if allowed}
    activated = {user for user, allowed, done in rows if allowed and done}
    assert len(activated) / len(eligible) == 2 / 3


def test_generated_all_time_query_returns_hand_worked_two_thirds():
    sql, _ = generate(metric(grain="all"), "postgres")
    # SQLite can execute this PostgreSQL query after replacing its numeric cast.
    sql = sql.replace("::numeric", " * 1.0")
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE signup_events (user_id TEXT, eligible INTEGER, activated INTEGER, is_test INTEGER)")
        db.executemany("INSERT INTO signup_events VALUES (?, ?, ?, 0)", [
            ("u1", 1, 1), ("u1", 1, 1), ("u2", 1, 1), ("u3", 1, 0), ("u4", 0, 1)])
        db.execute("ATTACH DATABASE ':memory:' AS analytics")
        db.execute("CREATE TABLE analytics.signup_events AS SELECT * FROM main.signup_events")
        actual = db.execute(sql).fetchone()[0]
    assert actual == pytest.approx(2 / 3)


def test_bigquery_has_explicit_monday_week_and_safe_divide():
    sql, _ = generate(metric(grain="week"), "bigquery")
    assert "DATE_TRUNC(DATE(`occurred_at`, 'UTC'), WEEK(MONDAY)) AS period" in sql
    assert "SAFE_DIVIDE(COUNT(DISTINCT IF(" in sql
    assert "GROUP BY 1\nORDER BY 1" in sql


def test_lint_warns_on_missing_timezone_and_null_rule():
    spec = metric()
    del spec["timezone"]
    del spec["null_policy"]
    sql, warnings = generate(spec, "postgres")
    assert len(warnings) == 2
    assert "TIME ZONE 'UTC'" in sql


def test_generation_warns_on_stderr_so_stdout_is_only_sql(tmp_path, capsys):
    source = FIXTURE.read_text(encoding="utf-8")
    path = tmp_path / "metric.yaml"
    path.write_text(source.replace("timezone: UTC\n", "").replace("null_policy: exclude\n", ""),
                    encoding="utf-8")
    assert main(["metric-sql", str(path)]) == 0
    captured = capsys.readouterr()
    assert captured.out.startswith("SELECT\n") and captured.out.endswith(";\n")
    assert "WARN" not in captured.out
    assert "WARN timezone missing" in captured.err


def test_filter_text_is_escaped_for_each_dialect():
    spec = metric(filters=[{"column": "customer", "equals": "O'Reilly\\West"}])
    postgres, _ = generate(spec, "postgres")
    bigquery, _ = generate(spec, "bigquery")
    assert "E'O\\'Reilly\\\\West'" in postgres
    assert "'O\\'Reilly\\\\West'" in bigquery


@pytest.mark.parametrize("changes,message", [
    ({"table": "users; DROP TABLE users"}, "invalid SQL identifier"),
    ({"grain": "hour"}, "grain"),
    ({"time_column": "x); DROP TABLE a"}, "invalid SQL identifier"),
    ({"denominator": {"column": "eligible", "equals": None}}, "equals: null"),
    ({"numerator": {"column": "eligible", "not_null": "yes"}}, "not_null"),
    ({"filters": "is_test = false"}, "filters must be a list"),
    ({"timezone": "UTC'; DELETE"}, "timezone"),
    ({"name": "activation.rate"}, "one SQL identifier"),
    ({"numerator": {"column": "score", "equals": 10 ** 400}}, "signed 64-bit"),
])
def test_bad_definition_is_refused(changes, message):
    with pytest.raises(ValueError, match=message):
        generate(metric(**changes), "postgres")


def test_fixture_cli_sql_and_lint(capsys):
    assert main(["metric-sql", str(FIXTURE), "--dialect", "bigquery"]) == 0
    output = capsys.readouterr().out
    assert "SAFE_DIVIDE(" in output
    assert "WARN" not in output
    assert main(["metric-sql", str(FIXTURE), "--lint"]) == 0
    assert capsys.readouterr().out == "PASS metric definition\n"


@pytest.mark.parametrize("body,message", [
    ("name: first\nname: second\n", "duplicate key"),
    ("name: !python/object:x\n", "unsupported YAML syntax"),
    ("name: first\n filters: []\n", "indentation"),
    ("numerator:\n  column: status\n  column: other\n", "duplicate key"),
    ("name: paid # comment\n", "inline comments"),
])
def test_restricted_yaml_fails_closed(tmp_path, body, message):
    path = tmp_path / "metric.yaml"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        read_spec(path)
