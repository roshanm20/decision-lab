# Compare channel credit across four attribution rules

**For** marketers deciding how much confidence to put in a channel report before shifting a budget.

## The problem it solves

A channel can look strong under first-touch credit and weak under last-touch credit. If the report hides the rule, the budget discussion starts from a misleading number. This tool applies four simple rules to the same conversion paths and shows where the channel totals disagree most. These are comparison rules, not estimates of causal lift.

## Run it

The [touchpoint CSV](../../examples/attribution_touches.csv) is illustrative. Its `example_data` column marks every row.

```
$ python -m decisionlab attribution examples/attribution_touches.csv
Conversions: 2 | Unconverted users: 1 | Issues: 0
Channel  First   Last  Linear  Time decay
-------  -----  -----  ------  ----------
Direct   1.000  1.000   1.000       1.000
Email    0.000  1.000   0.500       0.667
Search   1.000  0.000   0.500       0.333
Largest model disagreement: Email (1.000 conversions)
```

The first converted user saw Search, then Email seven days later. The second converted on a single Direct touchpoint. Search gets one full conversion under first touch and none under last touch. Linear splits the first conversion equally. With the default seven-day time-decay half-life, Search's older touch gets one third and Email gets two thirds. The unconverted third user receives no credit. Email and Search each have a spread of one conversion across the rules; the printed tie is broken by channel name.

## Input and method

Supply UTF-8 CSV columns `user`, `time`, `channel` and `converted`. Each row is one touchpoint. Use an ISO 8601 timestamp with a time zone, such as `2026-01-08T00:00:00Z`. Set `converted` to `1` on the conversion touchpoint and `0` on earlier touches. Each user may have one conversion, on the last touchpoint. A user with no conversion is counted but receives no credit. Repeated touchpoints count separately. Rows at the same instant keep file order.

First and last touch each give one conversion to one touchpoint. Linear gives each touchpoint `1 / number of touches`. Time decay gives a touchpoint weight of `2 ** (-days before conversion / half-life days)`, then divides each weight by the path's total. Set `--half-life-days` to a positive finite number to change the default of seven. The comparison sums each channel's credit over converted users. The disagreement is the difference between a channel's highest and lowest total across the four models.

The [Adobe attribution guide](https://business.adobe.com/content/dam/dx/us/en/resources/ebooks/proving-the-impact-of-marketing-on-revenue/proving-the-impact-of-marketing-on-revenue.pdf#page=10) describes the basic rule families. [Google Ads](https://support.google.com/google-ads/answer/6259715?hl=en) no longer offers first click, linear or time decay as supported models; this CLI is an offline comparison, not a platform replica.

Bad rows get line numbers. A user with an invalid touchpoint, a second conversion or a touchpoint after conversion is excluded rather than given partial credit. A wrong-width row or blank user ID can hide the affected path, so the command withholds all attribution until those rows are fixed. It exits with code `1` when there are issues.

## What it does not do

- It does not measure incremental lift or prove a channel caused a conversion. Use a controlled test to estimate incremental lift.
- It assigns one conversion per user and has no revenue amount, lookback window, cross-device identity resolution or account-level journey stitching.
- It expects a complete CSV export. A malformed row with no usable user ID cannot be tied back to a journey, so any output from a file with issues should be repaired before a budget decision.
