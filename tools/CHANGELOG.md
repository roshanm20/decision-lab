# Tool changelog

Tool-level history, newest first. Release-level history is in the top-level `CHANGELOG.md`. Format:

```
## YYYY-MM-DD  tool_name.py
What changed, and the problem it fixes. One or two lines.
```

The point of this file is to make improvement visible. A repo of forty one-off scripts is worth less than six tools that got better, but only if the getting better is legible from the outside.

## 2026-12-31  sus

Scores complete ten-item SUS replies with reverse-keyed even items, a mean, a seeded bootstrap interval and a broad grade band. Reports malformed rows by line.

## 2026-12-30  utm_audit

Audits campaign URLs for missing UTM fields, inconsistent spelling and likely campaign typos. Prints a cleaned mapping for human review without changing the links.

## 2026-12-29  npv

Compares project cash flows at several discount rates and reports IRR and simple payback. Refuses cash-flow patterns with ambiguous IRR.

## 2026-12-28  anomaly

Flags unusual daily KPI values after subtracting weekday medians. Uses a median absolute deviation score, reports missing dates and rejected rows, and says when zero dispersion makes the score undefined.

## 2026-12-24  metric-tree

Reads a small YAML metric tree, checks sum and product arithmetic, renders Markdown or Mermaid, and flags inputs whose one-unit increase cannot change the root at the current values.

## 2026-12-23  attribution

Compares first, last, linear and time-decay conversion credit from one touchpoint CSV, then names the channel whose credit changes most across models. Invalid or ambiguous user paths are excluded with explicit issues.

## 2026-12-22  breakeven

Calculates minimum whole units to cover fixed costs and shows the effect of price and unit-cost changes. With positive fixed costs, cells with no positive contribution are marked n/a rather than given a misleading target.

## 2026-12-21  metric-sql

Generates PostgreSQL and BigQuery rate queries from one checked YAML definition. Counts distinct eligible entities, guards an empty denominator, and warns when time zone or null rules are unstated.

## 2026-12-21  gtm-dedupe

Plans merges on matching business domains and normalised names from CSV or JSONL, keeps the oldest CRM record and owner, and sends conflicts for review. JSON output records each proposed action and rejected row.

## 2026-12-19  gtm-handoff

Receives or replays sales handoff events, keeps retries from creating extra records, and uses SQL to show which owners have overdue handoffs. An acceptance can arrive before its qualification without leaving the handoff open.

## 2026-12-17  okr-lint

Checks key results for numeric baselines and targets, consistent percent notation, and task wording. Points to the source lines that need review and can return a failing exit code for use in a script.

## 2026-12-15  case-math

Generates percentage, growth, break-even and market-sizing drills for case interviews. A saved seed replays the questions and worked answer key. An optional stopwatch measures the set against a practice time target.

## 2026-12-14  profile

Checks CSV shape, blank rates, duplicate keys, gaps in daily coverage and unusually large or small values before the export feeds a report. Supports composite keys and points to the source lines behind warnings.

## 2026-12-13  stickiness

Counts distinct users from an events CSV over trailing 1, 7 and 30 calendar days. Repeat visits count once per window, so the monthly count avoids the inflation caused by adding daily counts. Reports the daily and weekly shares of the monthly audience.

## 2026-10-08  kano
First version. Kano category per feature from paired present and absent survey answers, using the standard 5 by 5 evaluation table, with counts for all six codes and Better and Worse scores. Ties are reported and never broken silently. Notes flag close calls, features with under 30 replies and many contradictory answers. Standard library only. New example `examples/kano_survey.csv`, illustrative.

## 2026-10-07  ab-test
`analyze` takes `--variant` more than once and applies a Holm correction across the comparisons with control. The table shows raw and adjusted p and which variants survive, and the verdict names any that looked significant alone but fail after correction. Four variants at 0.05 each give about a 19 percent chance of a false winner, which the old single-variant output could not guard against. A single `--variant` behaves as before.

## 2026-10-06  market-size
An approach can now be several segments whose totals add, and the model can name `sam` and `som` shares so TAM, SAM and SOM are labelled in the output, with a simulated range for each. Only a one-chain model used to be possible, so a market made of segments had to be run as separate models and added by hand. Sensitivity is judged on the sum. Plain-list models behave as before, except the final line now reads `TAM` instead of `Estimate` when `serviceable` is set. New example `examples/market_size_lunch_segments.json`, illustrative.

## 2026-10-05  funnel
First version. Step conversion against the previous step with Wilson intervals, from a step-count CSV or an event log. Names the step with the lowest rate and says whether its interval overlaps the next lowest. Blank step counts are skipped and reported, rising counts are refused, and users who skip a step in an event log are counted and flagged. Standard library only.

## 2026-10-02  cohort
`--min-size N` marks cohorts under N customers with `*`, leaves them out of the average row, and says how many customers were left out. A 40-customer cohort used to get a row that looked as solid as one of 4,000. Default 0 keeps the old output. The CSV gets a `small` column when it is used.

## 2026-10-01  nps
First version. NPS from raw 0 to 10 replies with a confidence interval, and a z-test between two segments, so a few points of movement is not reported as a trend when it is noise. Warns under 30 replies and when every reply sits in one group. Plain Wald interval, and the docs say it is not the adjusted-Wald method. Standard library only.

## 2026-09-30  srm
`--daily FILE.csv` checks the running total after every day and each day alone, and names the first day the split goes wrong, so a broken split is caught mid-test. `--weight` sets unequal splits. Bad rows are reported by line number. Repeated daily looks raise the false alarm rate, which the docs say plainly. Optimizely uses a sequential test for this and this tool does not.

## 2026-09-29  unit-economics
First version. CAC, contribution, LTV and payback per customer from a JSON model with low and high values. Payback allows for churn instead of dividing CAC by contribution, LTV can be capped at a horizon, and a sensitivity table ranks inputs by swing in LTV / CAC. An "everything goes wrong at once" row covers the combined case that one-at-a-time testing misses. Standard library only.

## 2026-09-24  rice
`--shade` and `--drop` flags replace the fixed 30 percent shade and two-place threshold, both validated (shade between 0 and 1, drop at least 1). `--check-reach` runs the same fragility test against reach, since reach is often as much a guess as confidence. New column and message when it is used.

## 2026-09-23  srm
First version. Chi-square sample ratio mismatch check for experiments: expected split and observed counts in, a plain verdict on whether the assignment itself looks broken out. Defaults to a 0.01 p-value threshold rather than 0.05, since this check runs on every experiment. Standard library only, including the chi-square p-value itself.

## 2026-09-23  cohort
Moved into the package as `python -m decisionlab cohort`, logic unchanged. The old `tools/cohort_table.py` path still works. The demo now writes its CSV to a temp folder, because running it from the repo root once left a stray file that got committed. Messy-input handling is now a permanent test.

## 2026-09-19  cohort_table.py
First version. Monthly cohort retention from a transactions CSV, standard library only. Blanks the months a cohort has not reached yet instead of printing them as zero retention, and the average row only uses cohorts that have reached each month.
