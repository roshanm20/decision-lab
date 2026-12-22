"""Show when sales cover fixed costs, including price and unit-cost changes."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from fractions import Fraction

from decisionlab.common import format_table


TOOL = {
    "name": "breakeven",
    "persona": "consulting",
    "title": "Break-even units across price and cost",
    "summary": "Find the whole units needed to cover fixed costs and test price and cost changes",
    "doc": "docs/tools/breakeven.md",
}


def amount(value, label):
    try:
        result = Decimal(value)
    except (InvalidOperation, TypeError):
        raise ValueError(f"{label} must be a finite number") from None
    if not result.is_finite():
        raise ValueError(f"{label} must be a finite number")
    if result < 0:
        raise ValueError(f"{label} cannot be negative")
    if result >= Decimal("1000000000000") or result.as_tuple().exponent < -6:
        raise ValueError(f"{label} must be below 1 trillion with at most six decimal places")
    return result


def units(fixed, price, variable):
    """Return minimum whole units, or None when each sale cannot cover fixed cost."""
    if fixed == 0:
        return 0
    margin = Fraction(price) - Fraction(variable)
    if margin <= 0:
        return None
    quotient = Fraction(fixed) / margin
    return (quotient.numerator + quotient.denominator - 1) // quotient.denominator


def display(value):
    shown = format(value, "f")
    return shown.rstrip("0").rstrip(".") if "." in shown else shown


def grid(fixed, price, variable, price_step, cost_step):
    prices = [price - price_step, price, price + price_step]
    costs = [variable - cost_step, variable, variable + cost_step]
    return prices, [(cost, [units(fixed, p, cost) for p in prices]) for cost in costs]


def add_arguments(parser):
    parser.add_argument("--fixed-cost", required=True, help="fixed cost for the chosen period")
    parser.add_argument("--price", required=True, help="selling price per unit")
    parser.add_argument("--variable-cost", required=True, help="cost for each unit sold")
    parser.add_argument("--price-step", help="absolute price change in grid (default: 10%% of price)")
    parser.add_argument("--cost-step", help="absolute cost change in grid (default: 10%% of variable cost)")


def run(args):
    fixed = amount(args.fixed_cost, "fixed cost")
    price = amount(args.price, "price")
    variable = amount(args.variable_cost, "variable cost")
    if price <= variable:
        raise ValueError("price must exceed variable cost for a positive contribution per unit")
    price_step = amount(args.price_step, "price step") if args.price_step is not None else price * Decimal("0.1")
    cost_step = amount(args.cost_step, "cost step") if args.cost_step is not None else variable * Decimal("0.1")
    if price_step >= price:
        raise ValueError("price step must be less than price")
    if cost_step > variable:
        raise ValueError("cost step cannot exceed variable cost")
    margin = price - variable
    target = units(fixed, price, variable)
    print(f"Fixed cost: {display(fixed)} | Price: {display(price)} | Variable cost: {display(variable)}")
    print(f"Contribution per unit: {display(margin)} | Break-even units: {target}")
    prices, rows = grid(fixed, price, variable, price_step, cost_step)
    print("\nWhole units needed by price and variable cost")
    print(format_table(("Cost \\ Price", *(display(p) for p in prices)),
                       [(display(cost), *(str(n) if n is not None else "n/a" for n in counts))
                        for cost, counts in rows], left=(0,)))
    print("n/a: price does not exceed variable cost")
