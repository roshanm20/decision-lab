# System Usability Scale scores

**For** product teams summarising responses to the ten-item System Usability Scale (SUS).

## The problem it solves

Odd and even SUS items are scored in opposite directions. Adding raw answers can reverse the interpretation. This tool scores each complete response, then shows the mean, a sample interval and a broad grade band.

## Run it

The [CSV fixture](../../examples/sus_replies.csv) is illustrative. Every row says `example_data=illustrative`. Use the original ten SUS questions and store each respondent's 1-to-5 answers as `q1` through `q10`.

```
$ python -m decisionlab sus examples/sus_replies.csv
Complete replies: 4 | Rejected rows: 0
Respondent  SUS score
----------  ---------
R1              100.0
R2               75.0
R3               50.0
R4               25.0
Mean SUS: 62.5 | Broad grade: D
95% bootstrap percentile interval for mean: 37.5 to 87.5
Small sample: the mean and interval can shift sharply with more users.
```

R2 contributes `3` on each odd item and `3` on each even item. Ten contributions of `3`, multiplied by `2.5`, give a score of 75. The four scores average to 62.5. The interval is wide because it is based on only four illustrative replies.

## Input and method

Supply a UTF-8 CSV with `respondent`, `q1` through `q10`, and one row per person. Answers must be whole numbers from 1 to 5. Duplicate respondent IDs stop the analysis. Bad rows are reported by line and omitted; the command exits with code 1 so the export can be repaired.

For odd items, subtract 1 from the answer. For even items, subtract the answer from 5. Sum the ten contributions and multiply by 2.5, as specified in [Brooke's original SUS paper](https://germanupa.de/sites/default/files/2021-12/brooke1996sus.pdf#page=5). The 95% interval resamples complete respondent scores 2,000 times with a fixed seed and takes the 2.5th and 97.5th percentile of the means. At least two complete replies are needed for an interval. [MeasuringU discusses](https://measuringu.com/sample-sizes-for-sus-ci/) uncertainty around mean SUS scores.

The broad letter bands use [MeasuringU's curved grade scale](https://measuringu.com/how-to-interpret-a-rating-scale-without-historical-data/), collapsed to A at 78.9 or above, B at 72.6, C at 62.7, D at 51.7 and F below 51.7. The band is assigned from the mean shown to one decimal place. A SUS score is a scale score, not a percentage of users who succeeded.

## What it does not do

- It does not ask the SUS questions or check that respondents used the product first. It scores the answers you supply.
- The interval describes sampling variation for these respondents. It cannot correct a biased survey or prove what caused a low score.
- The grade is a broad benchmark label, not a pass or fail decision for a specific product. Check the study context and task observations.
- It does not compare product versions or show which usability issue caused a score.
