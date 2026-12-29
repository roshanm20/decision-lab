# Project NPV, IRR and payback

**For** consultants comparing a project against a required return.

## The problem it solves

Simple payback says when the initial spend is recovered, but ignores cash received later and the time value of money. This tool puts net present value (NPV), internal rate of return (IRR) and simple payback side by side. NPV changes with the discount rate, so it prints a small rate scenario table.

## Run it

The [CSV fixture](../../examples/npv_project.csv) is illustrative. Every row says `example_data=illustrative`. Period 0 is now, and later periods are equally spaced. Cash flows use one consistent currency unit.

```
$ python -m decisionlab npv examples/npv_project.csv
Periods: 2 | Initial outflow: -100.00 | Rejected rows: 0
Discount rate    NPV
-------------  -----
        0.00%  20.00
       10.00%   4.13
       20.00%  -8.33
IRR: 13.07% | Simple payback: 1.67 periods
```

At 10%, NPV is `-100 + 60/1.1 + 60/1.1^2 = 4.13` after rounding. The IRR is the rate that makes NPV zero. Simple payback reaches zero after one full period and two thirds of the second period. The 20% scenario has negative NPV even though simple payback still occurs. [Damodaran's corporate finance notes](https://pages.stern.nyu.edu/~adamodar/pdfiles/acf4E/presentations/invretA.pdf#page=38) define NPV and IRR using discounted project cash flows. [CFI explains](https://corporatefinanceinstitute.com/resources/financial-modeling/payback-period/) why payback can miss later cash flows.

## Input and method

Supply a UTF-8 CSV with unique, consecutive integer `period` values starting at 0 and a numeric `cash_flow` below one trillion in magnitude with at most six decimal places. It needs an initial outflow, then non-negative flows with at least one inflow. This conventional pattern makes IRR unique. Later outflows are refused because they can create [multiple IRRs](https://corporatefinanceinstitute.com/resources/accounting/unconventional-cash-flow/). Invalid rows are reported by line. If usable rows remain, the tool calculates with them and exits with code 1; repair the export before relying on the result.

Use `--rates 0,0.08,0.12` for 1 to 20 other discount rates written as decimals between 0 and 10. NPV sums each flow divided by `(1 + rate)^period`. IRR uses bisection over the same NPV function. Simple payback adds undiscounted flows and interpolates within the first period that recovers the initial spend. `not reached` means the supplied flows never pay back.

## What it does not do

- Cash flows are inputs, not forecasts. The tool does not estimate demand, taxes, working capital or terminal value.
- Periods must be equally spaced. It does not calculate date-based XIRR or discounted payback.
- The straight-line fraction inside a payback period assumes cash arrives evenly during that period.
- IRR can rank projects differently from NPV when project sizes differ. Compare their NPVs at a suitable hurdle rate before deciding.
