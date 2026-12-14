# Five checks before trusting a CSV

**For** analysts who need to check an export before joining it to a table or using it in a report.

## The problem it solves

A duplicate order ID can multiply revenue in a join. A missing day can look like zero sales. A peak may come from a typing error. Check the export before it feeds a chart or a business decision.

## Run it

```bash
python -m decisionlab profile orders.csv --key order_id --date order_date --numeric amount
python -m decisionlab profile line_items.csv --key order_id --key item_id --numeric amount --numeric quantity
```

Use a comma-separated UTF-8 file with a header. The row and null checks run on every file. Name the columns for the other checks. Repeat `--key` for a composite key, which must be unique as a combination. Repeat `--numeric` to check each specified column. Dates must be `YYYY-MM-DD` and should already use your reporting time zone.

`PASS` means the check found no issue in the rows it examined. `WARN` means it found an issue, needed more data, or was skipped because the corresponding column was unspecified. A printed warning keeps the command's successful exit code. A missing column or unreadable CSV returns an error.

## Example with command output

The [example CSV](../../examples/profile_orders.csv) contains illustrative orders. One channel is blank, one key repeats, one day is absent and one amount stands out.

```
$ python -m decisionlab profile examples/profile_orders.csv --key order_id --date order_date --numeric amount
PASS Rows: 8 usable, 0 malformed
WARN Nulls: blank cells = 1
Column        Blank  Null rate
------------  -----  ---------
order_id          0       0.0%
order_date        0       0.0%
amount            0       0.0%
channel           1      12.5%
example_data      0       0.0%
WARN Duplicate keys: repeated keys = 1, extra rows = 1, blank keys = 0
  same key on lines 5, 6
WARN Date gaps (order_date): 2026-12-01 to 2026-12-05, missing days = 1, invalid dates = 0
  2026-12-03
WARN Extreme values (amount): outside [6.5, 20.5] = 1, invalid numbers = 0
  line 9: 100
```

## How to read it

One blank channel out of eight rows gives a null rate of 12.5%. The matching key on lines 5 and 6 means a join on order ID could match twice. Ask about the missing 3 December before treating that day as zero sales. Review the amount of 100 on line 9 against the source. The other orders may be small, or 100 may be a genuine larger sale.

## The method

- **Rows.** Count data rows with the expected number of fields. Skip empty lines. Report wrong-width rows by line, then exclude them from the other checks. Invalid quoting stops the scan when the CSV parser cannot identify the next row reliably.
- **Nulls.** Divide the count of empty or whitespace-only cells in each column by the number of usable rows. Literal values such as `NULL`, `NA` and `0` count as data.
- **Duplicate keys.** Group rows with complete keys after trimming surrounding whitespace. For a group of size three, report one repeated key and two extra rows. Report blank key components separately.
- **Date gaps.** Compare distinct valid dates from the earliest to the latest. List missing calendar days as ranges and report invalid dates by line.
- **Extreme values.** With at least four finite numbers, estimate the lower and upper quartiles by linear interpolation over the sorted observations using Python's inclusive method. The interquartile range is the difference between these quartiles. Flag values strictly outside the fences at 1.5 times that range below the lower quartile and above the upper quartile. Blank cells go to the null check. Non-numeric values and infinities produce warnings with line numbers. The fence rule comes from the [NIST handbook](https://itl.nist.gov/div898/handbook/prc/section1/prc16.htm), which uses a different quartile convention in its example.

## What it does not do

- The row check can count an export and detect malformed records. Use an expected source total to check whether the export is complete.
- Compare date coverage to your reporting calendar. This check includes weekends, gives one report for the whole file, and cannot see missing days outside the observed range.
- Outlier flags are prompts for investigation. A constant middle half gives a zero interquartile range, so any different amount will be flagged. This can be normal for data with many repeated values.
- The command holds the export in memory. Use warehouse-level checks for files that will not fit.
