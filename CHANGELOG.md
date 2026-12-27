# Changelog

Releases are cut on Sundays when the week changed the tools. Versions follow semantic versioning: a new tool or option is a minor bump, a fix is a patch.

## 0.6.0, 2026-12-27

### Added

- `gtm-dedupe` proposes account merges only when business domain and normalised name agree, and flags uncertain pairs for review.
- `metric-sql` generates PostgreSQL and BigQuery rate queries from a checked metric definition.
- `breakeven` finds minimum whole units and shows a price by variable-cost grid.
- `attribution` compares first, last, linear and time-decay channel credit on the same conversion paths.
- `metric-tree` checks sum and product relationships, then renders Markdown and Mermaid views.
- [A proposed account-level activation metric](bi/metric-library/2026-12-26-workspace-activation.md) defines a cohort, time window, SQL and failure cases for an illustrative analytics product.

## 0.5.0, 2026-12-20

### Added

- `stickiness` counts distinct active users over trailing daily, weekly and monthly windows and reports daily and weekly shares of the monthly audience.
- `profile` checks CSV row counts, missing values, duplicate keys, date gaps and numeric outliers before the data feeds a report.
- `case-math` gives repeatable, timed interview drills on percentages, growth, break-even and market sizing, with worked answers.
- `okr-lint` checks draft key results for numeric baselines, numeric targets and wording that reads like a task.
- `gtm-handoff` accepts or replays synthetic sales handoff webhooks into SQLite, handles retries and out-of-order delivery, and reports overdue handoffs by owner.
- [Perplexity competitor brief teardown](content/teardowns/2026-12-19-perplexity-competitor-brief.md) compares published prices and sets out a pilot for measuring source accuracy and analyst time.

### Fixed

- The Python 3.9 CI job uses Ubuntu 24.04 so GitHub Actions can install that Python version.

## 0.4.0, 2026-10-11

### Added

- `funnel` for BI analysts: step conversion with Wilson intervals from a step-count CSV or an event log, and the step that leaks most. Blank counts are skipped and reported, rising counts are refused.
- `kano` for product managers: Kano category per feature from paired survey answers, using the standard 5 by 5 table. Ties are reported and never broken silently, and close calls and small samples are flagged.

### Changed

- `market-size` takes segments whose totals add, and labels TAM, SAM and SOM in the output.
- `ab-test` takes several variants and applies a Holm correction, saying which survive.

## 0.3.0, 2026-10-04

### Added

- `unit-economics` for consultants: CAC, contribution, LTV and payback from a JSON model. Payback allows for churn, and a sensitivity table ranks inputs by their swing in LTV / CAC.
- `nps` for product managers: NPS from raw 0 to 10 replies with a confidence interval, and a z-test between two segments. Uses the plain Wald interval, which the docs say.
- A note re-checking a published 336 percent A/B test win with `ab-test`.

### Changed

- `srm` takes `--daily FILE.csv` to check the split after every day and name the first bad day, and `--weight` for unequal splits.
- `cohort` takes `--min-size N` to mark small cohorts and leave them out of the average row.

## 0.2.0, 2026-09-27

### Added

- `srm` for marketers: chi-square sample ratio mismatch check for experiments, a plain verdict on whether the assignment itself looks broken. Defaults to a 0.01 p-value threshold rather than 0.05, since this check runs on every experiment.

### Changed

- `rice` takes `--shade` and `--drop` flags in place of the fixed 30 percent shade and two-place threshold, and an optional `--check-reach` runs the same fragility test against reach.

### Fixed

- `compact()` in `decisionlab/common.py` rounded any value from 1 to 99 to a whole number, so 1.5 printed as 2. It now only rounds to a whole number above 100 or when the value already is one, so 1.5 stays 1.5.

## 0.1.0, 2026-09-23

The repo became an installable toolkit.

### Added

- `decisionlab` Python package with one command line: `python -m decisionlab list`.
- `market-size` for consultants: top-down and bottom-up sizing, a check that the two approaches agree, a sensitivity ranking of the assumptions, and a simulated P10 to P90 range. Lakh and crore formatting.
- `ab-test` for marketers: sample size before a test, and after it, significance plus a plain answer on whether a flat result could have shown the effect you care about.
- `rice` for product managers: RICE ranking plus a check on which positions depend on one confidence guess.
- Tests that check numbers worked out by hand, not just that code runs: the 3,841 per arm sample size, and the p-value, interval and detectable effect of a flat test.
- `scripts/check.py`, which every commit has to pass.

### Changed

- `cohort` moved into the package as `python -m decisionlab cohort`. The old `tools/cohort_table.py` path still works. Its demo now writes to a temp folder instead of the repo.
- The roadmap replaced the backlog, and the daily run now builds tools on four or five days of the week, five when there is no journal note for Thursday.

### Fixed

- Two claims in the cohort write-up described the synthetic demo as if it were a real-world pattern. The demo's own output contradicted one of them.
- The first weekly log was listed as a finished piece with "Not yet written" as its summary.
- `ab-test` gave a wrong verdict when the control rate was 0 or 100 percent, `market-size` reported agreement when one approach came to zero, and malformed inputs to all three new tools could crash instead of giving a clear message. Each now has a test.
- `cohort` accepted impossible dates like 31 February, and a single mistyped future year silently switched off the blanking of unreached months.
