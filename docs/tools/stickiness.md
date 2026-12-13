# Active users and stickiness

**For** BI analysts and product teams reporting how often an active audience returns.

## The problem it solves

Adding daily unique users across a month counts someone again on every day they return. Count distinct user IDs over the full window to measure how many people were active. The [analysis of daily unique-user rollups](../../bi/analyses/2026-09-21-unique-user-double-counting.md) walks through the counting mistake.

## Run it

```bash
python -m decisionlab stickiness events.csv
python -m decisionlab stickiness events.csv --as-of 2026-04-30
```

Use a CSV with `user` and `date` columns. A row represents one qualifying activity event. Give dates in `YYYY-MM-DD` in your reporting time zone. Extra columns are ignored. Blank users, invalid calendar dates and rows with the wrong number of columns are reported and skipped. The report uses the latest valid event date unless you supply `--as-of`.

## Example with command output

The [example CSV](../../examples/stickiness_events.csv) contains illustrative events. Ada appears twice on the report date and again the day before.

```
$ python -m decisionlab stickiness examples/stickiness_events.csv --as-of 2026-04-30
Active users through 2026-04-30 (inclusive)
  DAU (1 day): 2
  WAU (7 days): 3
  MAU (30 days): 5
  DAU / MAU: 40.0%
  WAU / MAU: 60.0%
```

## How to read it

Ada and Ben are the two daily active users. Chi joined them in the trailing week. Dev and Eva bring the trailing 30-day audience to five. Farah last appeared on 31 March, one day outside that window. Two of the five monthly users were active on 30 April, so the daily share is 40%.

## The method

Daily active users (DAU), weekly active users (WAU) and monthly active users (MAU) count distinct user IDs over trailing 1, 7 and 30 calendar days. Every window includes the report date and ignores later events. DAU divided by MAU and WAU divided by MAU give the daily and weekly shares of the 30-day audience. Both ratios are undefined when MAU is zero.

## What it does not do

- Monthly active users use a trailing 30-day window. For calendar-month reporting, count users over the actual start and end of the month.
- Choose which events qualify as activity before exporting the CSV. The command counts every valid input row as activity.
- A single snapshot cannot tell you whether the people active today were active on earlier days. Use cohort retention for that question.
- Results depend on stable user IDs and a complete export. Check that the CSV covers the whole reporting window.
