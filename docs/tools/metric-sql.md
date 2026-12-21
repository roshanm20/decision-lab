# One rate definition for two SQL engines

**For** analysts who need a rate to mean the same thing in PostgreSQL and BigQuery reports.

## The problem it solves

Two analysts can use the same metric name but count different entities, eligibility rules or time buckets. A denominator of zero can also break a report. `metric-sql` reads one YAML definition, checks its shape and generates a distinct-entity rate query for either engine. It leaves database execution to you.

## Run it

Run the [illustrative metric definition](../../examples/metric_activation.yaml):

```
$ python -m decisionlab metric-sql examples/metric_activation.yaml --dialect postgres
SELECT
  date_trunc('day', "occurred_at" AT TIME ZONE 'UTC')::date AS period,
  COUNT(DISTINCT CASE WHEN ("eligible" = TRUE) AND ("activated" = TRUE) THEN "user_id" END)::numeric / NULLIF(COUNT(DISTINCT CASE WHEN "eligible" = TRUE THEN "user_id" END), 0) AS "activation_rate"
FROM "analytics"."signup_events"
WHERE ("is_test" = FALSE)
GROUP BY 1
ORDER BY 1;
```

```
$ python -m decisionlab metric-sql examples/metric_activation.yaml --dialect bigquery
SELECT
  DATE(`occurred_at`, 'UTC') AS period,
  SAFE_DIVIDE(COUNT(DISTINCT IF((`eligible` = TRUE) AND (`activated` = TRUE), `user_id`, NULL)), COUNT(DISTINCT IF(`eligible` = TRUE, `user_id`, NULL))) AS `activation_rate`
FROM `analytics`.`signup_events`
WHERE (`is_test` = FALSE)
GROUP BY 1
ORDER BY 1;
```

The numerator counts eligible users who activated. The denominator counts eligible users. The same user can appear on several rows and still counts once. An empty eligible group produces `NULL`, using PostgreSQL `NULLIF` or BigQuery [`SAFE_DIVIDE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/mathematical_functions). In a hand-worked example with three eligible IDs, two activated IDs and one duplicate event, the rate is `2 / 3`.

Use `--lint` to check a definition without printing SQL. It exits with code `1` when the time zone or null policy is unstated, and code `2` for invalid input. With no `--lint`, it prints SQL to standard output and warnings to standard error, so redirecting standard output writes only SQL. The default SQL dialect is PostgreSQL.

## Definition and method

The YAML mapping needs `name`, `table`, `entity`, `grain`, `numerator` and `denominator`. `grain` is `all`, `day`, `week` or `month`. A time grain also needs `time_column`. Set `timezone` to the report's time zone and `null_policy: exclude` to make both choices explicit. Without them, lint warns and SQL uses UTC and excludes null entity IDs. `filters` is an optional list applied before both counts. Each denominator, numerator and filter condition needs a `column` and exactly one of `equals: value` or `not_null: true/false`. The numerator is always intersected with the denominator condition, so it cannot count an ineligible row.

The generator accepts simple dotted table names and identifier-safe column names, not raw SQL expressions. It quotes identifiers and escapes string values for the selected dialect. PostgreSQL uses `date_trunc` with an explicit time zone. BigQuery uses `DATE` and, for weekly grain, `WEEK(MONDAY)`. The [PostgreSQL time function docs](https://www.postgresql.org/docs/16/functions-datetime.html), [BigQuery date function docs](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/date_functions) and [BigQuery lexical docs](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/lexical) describe those behaviours. The standard-library parser accepts only the mapping and list YAML used by this metric schema. It rejects tags, aliases and other YAML features.

## What it does not do

- It generates SQL but does not connect to a warehouse, check actual column types or execute a query against production data. Run it on a staging table and inspect the result before using it in a report.
- An eligibility and activation condition must hold on the same row. If they live on separate event rows, build a user-level table first.
- It only supports a distinct-entity rate from one table, simple equality or null checks, and the four listed grains. It does not handle joins, arbitrary expressions, or a BigQuery project ID containing a hyphen.
- It supports a restricted YAML subset: two-space indentation, scalar fields, condition mappings and a list of filters. It does not support inline comments, anchors, tags or multiline strings.
- It validates time zone syntax but cannot confirm that a named zone is supported by the target database. Time grains expect a PostgreSQL `timestamptz` column or a BigQuery `TIMESTAMP` column. A PostgreSQL `timestamp without time zone` needs an explicit source-zone conversion before use here.
