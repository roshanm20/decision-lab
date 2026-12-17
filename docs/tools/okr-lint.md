# Check objectives and key results

**For** product teams reviewing draft objectives and key results (OKRs) before a planning meeting.

## The problem it solves

Launching a guided setup tells the team what it shipped. Tracking seven-day activation shows whether more users got started. Record the starting value and intended result so the team can check that change. [Google's OKR playbook](https://www.whatmatters.com/resources/google-okr-playbook) and [Asana's OKR template](https://asana.com/resources/okr-meaning) describe this approach.

## Run it

```bash
python -m decisionlab okr-lint quarterly_goals.csv
python -m decisionlab okr-lint quarterly_goals.csv --strict
```

Export a comma-separated UTF-8 file with one row per key result. Use the column names `objective`, `key_result`, `baseline` and `target`. Repeat the objective for each of its key results. Extra columns can hold the owner, metric definition or deadline.

Put signed or unsigned numbers such as `0`, `-2.5` or `42%` in the baseline and target cells. Use plain digits with an optional decimal point and percent sign. Keep the units in the key result text or another column. If you write `42%` in one cell, use percent notation in the other too. When the line has a date or a number only in its description, enter the baseline and target in their own fields so they can be checked.

The command prints a review report and exits with `0`. With `--strict`, it exits with `1` when one or more rows need review or have the wrong number of fields. An unreadable file, invalid header or absence of records gives exit code `2` in either mode.

## Example with command output

The [example CSV](../../examples/okr_lint.csv) contains illustrative objectives and key results.

```
$ python -m decisionlab okr-lint examples/okr_lint.csv
OKR check | passed: 2 | review: 3 | skipped: 0

Line 3 | Make onboarding easier / Launch guided setup in Q1
  - Enter a numeric baseline in the baseline column.
  - Enter a numeric target in the target column.
  - Starts with 'launch'. Check that this measures an outcome.

Line 4 | Make onboarding easier / Reduce median minutes to first report
  - Enter a numeric baseline in the baseline column.

Line 5 | Improve support operations / Publish five internal guides
  - Starts with 'publish'. Check that this measures an outcome.
```

## How to read it

Line 3 gives a launch deadline. Replace it with the change in activation you expect to see or record the launch as supporting work. Line 4 already names a time metric and has a target of eight minutes. Measure the starting time so the team can tell how much it needs to move. Line 5 has both numbers and still gets a warning. Publishing five guides describes the work. A measure such as the share of tickets resolved using the guides would describe its effect.

## The method

Each row is checked for an objective, a key result statement, and numeric baseline and target fields. Percent signs must agree. The wording check looks at the start of the statement for a small list of task verbs, including `launch`, `build`, `ship`, `publish` and `roll out`. It flags the wording for review even when the row has two valid numbers. Blank lines are ignored, and rows with the wrong number of fields are reported by source line and skipped.

## What it does not do

- The wording check uses a fixed list of English verbs. Read flagged results in context, especially when a kept commitment depends on a specific milestone.
- The numeric check validates written values and percent notation. Confirm that both values use the same metric definition, scale and source.
- Assess the target's ambition, deadline and connection to the objective with the team.
