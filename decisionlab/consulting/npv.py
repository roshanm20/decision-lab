"""Compare project cash flows without confusing payback with value creation."""

from __future__ import annotations

import math
from decimal import Decimal, InvalidOperation

from decisionlab.common import format_table, read_table

TOOL = {
    "name": "npv",
    "persona": "consulting",
    "title": "Project NPV, IRR and payback",
    "summary": "Compare cash flow value across discount rates and report simple payback",
    "doc": "docs/tools/npv.md",
}


def load_flows(path):
    header, rows, widths = read_table(path)
    if not {"period", "cash_flow"} <= set(header):
        raise ValueError("CSV needs period and cash_flow columns")
    issues = [f"Line {line}: wrong number of CSV columns ({width} cells)" for line, width in widths]
    flows = {}
    for line, cells in rows:
        record = dict(zip(header, cells))
        try:
            period = int(record["period"])
            value = Decimal(record["cash_flow"])
            if period < 0 or not value.is_finite() or value.copy_abs() >= Decimal("1e12") or value.as_tuple().exponent < -6:
                raise ValueError("period must be non-negative and cash_flow finite below 1 trillion with at most six decimal places")
        except (ValueError, InvalidOperation) as exc:
            issues.append(f"Line {line}: {exc}")
            continue
        if period in flows:
            raise ValueError(f"duplicate period {period} on lines {flows[period][0]} and {line}")
        flows[period] = (line, value)
    if not flows:
        raise ValueError("no usable cash flows" + ("\n" + "\n".join(issues) if issues else ""))
    periods = sorted(flows)
    if periods != list(range(len(periods))):
        raise ValueError("periods must start at 0 and be consecutive" +
                         ("\n" + "\n".join(issues) if issues else ""))
    values = [flows[p][1] for p in periods]
    if len(values) < 2 or values[0] >= 0 or any(v < 0 for v in values[1:]) or not any(v > 0 for v in values[1:]):
        raise ValueError("need an initial outflow and at least one later inflow, with no later outflows")
    return values, issues


def present_value(flows, rate):
    if not math.isfinite(rate) or rate <= -1:
        raise ValueError("discount rate must be finite and greater than -1")
    if rate == 0:
        return float(sum((Decimal(str(value)) for value in flows), Decimal(0)))
    total = 0.0
    for value in reversed(flows):
        total = float(value) + total / (1 + rate)
    return total


def internal_rate(flows):
    low, high = math.nextafter(-1.0, 0.0), 1.0
    low_value = present_value(flows, low)
    if low_value == 0:
        return low
    if low_value < 0:
        raise ValueError("IRR is too close to -100% to resolve")
    while present_value(flows, high) > 0:
        if high == 1e12:
            raise ValueError("IRR exceeds supported search range")
        high = min(high * 2, 1e12)
    for _ in range(100):
        mid = (low + high) / 2
        if present_value(flows, mid) > 0:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def payback(flows):
    balance = Decimal(str(flows[0]))
    for period, value in enumerate(flows[1:], 1):
        previous = balance
        amount = Decimal(str(value))
        balance += amount
        if balance >= 0:
            return float(period - 1 + (-previous / amount))
    return None


def add_arguments(parser):
    parser.add_argument("file", help="CSV with period and cash_flow columns")
    parser.add_argument("--rates", default="0,0.1,0.2", help="comma-separated discount rates as decimals")


def run(args):
    flows, issues = load_flows(args.file)
    try:
        rates = [float(part.strip()) for part in args.rates.split(",")]
    except ValueError:
        raise ValueError("rates must be comma-separated numbers") from None
    if not rates or len(rates) > 20 or any(not math.isfinite(r) or r < 0 or r > 10 for r in rates):
        raise ValueError("supply 1 to 20 finite discount rates between 0 and 10")
    print(f"Periods: {len(flows) - 1} | Initial outflow: {flows[0]:.2f} | Rejected rows: {len(issues)}")
    print(format_table(("Discount rate", "NPV"),
                       [(f"{rate:.2%}", f"{present_value(flows, rate):.2f}") for rate in rates]))
    recovered = payback(flows)
    print(f"IRR: {internal_rate(flows):.2%} | Simple payback: {recovered:.2f} periods" if recovered is not None
          else f"IRR: {internal_rate(flows):.2%} | Simple payback: not reached")
    for issue in issues:
        print(issue)
    return 1 if issues else 0
