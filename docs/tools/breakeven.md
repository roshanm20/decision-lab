# Break-even units across price and cost

**For** founders and case interview candidates who need to test whether a sales target covers fixed costs.

## The problem it solves

Dividing fixed cost by price ignores the cost of each sale. Reporting a fractional unit also hides the last sale needed to cover the balance. This tool uses contribution per unit, rounds the target up to a whole unit and shows how the answer changes with price and variable cost.

## Run it

Use costs and prices from the same currency and period. These inputs are illustrative, not actual company figures.

```
$ python -m decisionlab breakeven --fixed-cost 1000 --price 30 --variable-cost 20 --price-step 5 --cost-step 5
Fixed cost: 1000 | Price: 30 | Variable cost: 20
Contribution per unit: 10 | Break-even units: 100

Whole units needed by price and variable cost
Cost \ Price   25   30   35
------------  ---  ---  ---
15            100   67   50
20            200  100   67
25            n/a  200  100
n/a: price does not exceed variable cost
```

The centre cell is the stated case: `1000 / (30 - 20) = 100` units. A price of 30 and unit cost of 15 needs 67 units because 66 contribute only 990. At price 25 and cost 25, every sale contributes zero, so there is no finite break-even volume. The grid gives possible targets, not a forecast of demand.

`--fixed-cost`, `--price` and `--variable-cost` are required. The optional `--price-step` and `--cost-step` set absolute changes around the base case. Each defaults to ten percent of its base input. Negative or non-finite inputs are refused. Each input must be below 1 trillion and have at most six decimal places. The price must exceed variable cost in the base case. The lower grid price must stay positive and the lower cost cannot be negative.

## The method

Contribution per unit is price less variable cost. Minimum whole break-even units are the ceiling of fixed cost divided by contribution. Decimal inputs are converted to an exact fraction before rounding, so a small gap above a whole number still requires the next unit. The [U.S. Small Business Administration's break-even guide](https://legacy.sba.gov/es/node/56191) gives the same unit formula. The sensitivity grid changes one price and one unit cost at a time and recalculates each cell. With positive fixed cost, it marks nonpositive contribution as `n/a`.

## What it does not do

- It does not estimate demand, sales capacity or whether the required volume is achievable.
- It assumes a single product with a constant unit price and cost over the chosen period. Bulk discounts, a product mix and step changes in fixed cost need another model.
- It does not calculate margin of safety without an actual or budgeted sales volume.
- With zero fixed cost, the minimum target is zero units even in a grid cell with no positive contribution. That says nothing about whether selling at that price would make money.
