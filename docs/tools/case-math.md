# Timed case interview maths

**For** people practising the calculations that come up in case interviews.

## The problem it solves

Reading a worked case makes its maths look easier than doing it under time pressure. Solve a short set before opening the answer key, then check the denominator, units and rounding as well as the result. [Princeton's case interview preparation guide](https://careerdevelopment.princeton.edu/guides/interviews/case-interview-preparation) recommends practising mental maths.

## Run it

```bash
python -m decisionlab case-math --timed
python -m decisionlab case-math --topic break-even --count 5 --seconds-per-question 45 --seed 19
python -m decisionlab case-math --topic break-even --count 5 --seconds-per-question 45 --seed 19 --answers
```

The default set rotates through percentages, growth, break-even and market sizing. Pick one with `--topic percentages`, `--topic growth`, `--topic break-even` or `--topic market-sizing`. The default is eight questions at a target of 30 seconds each.

With `--timed`, the clock starts after the questions print. Write down your workings, then press Enter for the elapsed time and answer key. The target is a guide and the command lets you finish at your own pace. To practise without the stopwatch, save the printed seed and rerun with the same topic and count plus `--answers` when you are ready to mark the set.

## Example with command output

All prompts and numbers are illustrative.

```
$ python -m decisionlab case-math --seed 19 --count 4 --answers
Case maths | seed 19 | topic mixed
Time target: 120 s (30 s per question)

Questions (illustrative)
1. A store received 1,960 orders, of which 5% came from new customers. How many orders was that?
2. Sales moved from 3,900 to 3,120 units year over year. What was the percentage change?
3. Monthly fixed costs are INR 11,000. Price is INR 100 per unit and variable cost is INR 50 per unit. What is the minimum number of whole units to sell per month to avoid a loss?
4. A town has 75,000 households. Each month 25% buy an average of 4 packs each. How many packs do households buy per year if this pattern holds?

Worked answers
1. 98 orders. 1,960 * 5 / 100.
2. -20%. (3,120 - 3,900) / 3,900 * 100.
3. 220 units per month. Divide 11,000 by (100 - 50) and round up to a whole unit.
4. 900,000 packs per year. 75,000 * 25 / 100 = 18,750 buying households per month. Multiply by 4 packs and 12 months.
```

## The method

- **Percentage.** Multiply the given total by the percentage divided by 100.
- **Growth.** Divide the change by the starting amount. A fall from 3,900 to 3,120 is a drop of 780, one fifth of the starting value, so the result is -20%.
- **Break-even.** Subtract variable cost from price to find the contribution per unit. Divide fixed costs by that contribution and round up to a whole unit. [U.S. Small Business Administration break-even guide](https://legacy.sba.gov/business-guide/plan-your-business/calculate-your-startup-costs/break-even-point)
- **Market sizing.** Apply the buyer share to all households. Multiply buying households by packs per month and then by 12. State the final unit as packs per year. [Cornell consulting and casing guide](https://bpb-us-e1.wpmucdn.com/blogs.cornell.edu/dist/e/572/files/2024/10/Official-Consulting-Overview-Booklet-UPDATED-FINAL-spet-28-2023.pdf#page=10)

## What it does not do

- The timed mode measures the full set. It does not impose a countdown or track time per question.
- Use the worked key to mark your own answers. The tool does not collect or grade them.
- The prompts give you the inputs. Practise choosing and defending assumptions separately in a full case.
