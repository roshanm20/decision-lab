# Unusual KPI days after weekday adjustment

**For** analysts who need to decide which daily KPI changes deserve investigation.

## The problem it solves

A normal weekend drop can look like a failure if every day shares one baseline. A single spike can also pull a mean and standard deviation enough to hide itself. This tool compares each day with its weekday's median, then scores the remaining differences with a median absolute deviation (MAD). A flag is a prompt to inspect the source data and the business context.

## Run it

The [CSV fixture](../../examples/anomaly_daily.csv) is illustrative. Every row has `example_data=illustrative`; it contains a planted Wednesday spike.

```
$ python -m decisionlab anomaly examples/anomaly_daily.csv
Days: 35 | Flagged: 1 | Missing dates: 0 | Rejected rows: 0
Residual median: 0 | MAD: 1 | Threshold: 3.5
Date        Day  Value  Weekday median  Deviation  Robust z
----------  ---  -----  --------------  ---------  --------
2026-01-21  Wed  140.0           111.0        +29  +19.5605
```

The five illustrative Wednesdays are 108, 109, 140, 111 and 112. Their median is 111. The planted value of 140 sits 29 above it. The residual median across all days is zero and its MAD is one, so the modified score is `0.6745 * 29 / 1 = 19.5605`. Normal weekend levels are lower than weekday levels but are not flagged.

## Input and method

Supply a UTF-8 CSV with `date` in `YYYY-MM-DD` form and a finite numeric `value`. Each date must appear once. Extra columns are ignored. Values with magnitude of one trillion or more are refused to bound the input scale. The tool needs at least four observations for every weekday present in the file. It reports rejected rows by line, keeps usable rows, and exits with code `1` if rows were rejected. If too few usable rows remain, it also reports the known bad-row lines and exits with code `2`. A duplicate date stops the analysis because the daily value is ambiguous.

For each observed weekday, take the median value. Subtract that median from each day's value. Take the median of those residuals, then the median of their absolute deviations from that centre. The modified score is `0.6745 * (residual - residual median) / MAD`. Flag a day when the absolute score exceeds `--threshold`, which defaults to 3.5. [NIST defines MAD and its scale factor](https://www.itl.nist.gov/div898/software/dataplot/refman2/auxillar/mad.htm) and describes [3.5 as a possible-outlier threshold](https://itl.nist.gov/div898/handbook/eda/section3/eda35h.htm). A weekday-specific baseline addresses the kind of weekly pattern discussed in [Forecasting: Principles and Practice](https://otexts.com/fpptr/weekly.html).

When MAD is zero, no scaled score exists. The tool says so and flags any nonzero adjusted deviation with `n/a` in the score column. It also reports the number of missing calendar dates between the first and last usable rows; it does not fill them with zero.

## What it does not do

- It uses the full supplied file to set weekday baselines, including the flagged day and days after it. It is a retrospective check, not a live detector that only uses past data.
- It does not account for holidays, promotions, long-term trends or several seasonal patterns. Review a flag against those before calling it a data problem.
- A threshold is a screening rule, not a probability or a root-cause diagnosis. The NIST guidance calls such points potential outliers.
- If rejected rows or missing dates change the weekday mix, the result can change when the export is repaired. Check data completeness before using the flags in a decision.
