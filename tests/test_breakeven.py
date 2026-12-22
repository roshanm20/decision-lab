from decimal import Decimal

import pytest

from decisionlab.cli import main
from decisionlab.consulting.breakeven import grid, units


def test_whole_units_are_rounded_up_from_hand_worked_case():
    # 1,000 / (30 - 23) = 142.857..., so 143 whole units are needed.
    assert units(Decimal("1000"), Decimal("30"), Decimal("23")) == 143
    assert 142 * 7 < 1000 <= 143 * 7


def test_grid_marks_unprofitable_scenario_and_keeps_centre():
    prices, rows = grid(Decimal("1000"), Decimal("30"), Decimal("20"),
                        Decimal("5"), Decimal("5"))
    assert prices == [Decimal("25"), Decimal("30"), Decimal("35")]
    assert rows[1][1] == [200, 100, 67]
    assert rows[2][1][0] is None  # 25 price, 25 cost


def test_rounding_does_not_lose_a_tiny_gap_above_an_integer():
    assert units(Decimal("1"), Decimal("1"), Decimal("1e-30")) == 2


def test_zero_fixed_cost_needs_no_sales_even_in_flat_margin_grid_cell():
    assert units(Decimal("0"), Decimal("25"), Decimal("25")) == 0


def test_cli_prints_deterministic_grid(capsys):
    assert main(["breakeven", "--fixed-cost", "1000", "--price", "30",
                 "--variable-cost", "20", "--price-step", "5", "--cost-step", "5"]) == 0
    output = capsys.readouterr().out
    assert "Break-even units: 100" in output
    assert "Cost \\ Price   25   30   35" in output
    assert "n/a" in output


@pytest.mark.parametrize("field,value,message", [
    ("--fixed-cost", "-1", "fixed cost cannot be negative"),
    ("--fixed-cost", "nan", "finite number"),
    ("--price", "20", "price must exceed"),
    ("--variable-cost", "infinite", "finite number"),
    ("--price-step", "30", "price step must be less"),
    ("--cost-step", "21", "cost step cannot exceed"),
    ("--variable-cost", "0.0000001", "six decimal places"),
    ("--fixed-cost", "1000000000000", "below 1 trillion"),
])
def test_bad_input_is_refused(field, value, message, capsys):
    args = {"--fixed-cost": "1000", "--price": "30", "--variable-cost": "20",
            "--price-step": "5", "--cost-step": "5"}
    args[field] = value
    argv = ["breakeven"] + [part for pair in args.items() for part in pair]
    assert main(argv) == 2
    assert message in capsys.readouterr().err
