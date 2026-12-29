from pathlib import Path

import pytest

from decisionlab.cli import main
from decisionlab.consulting.npv import internal_rate, load_flows, payback, present_value


FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "npv_project.csv"


def test_hand_worked_project(capsys):
    flows, issues = load_flows(FIXTURE)
    assert flows == [-100, 60, 60] and issues == []
    assert present_value(flows, 0.1) == pytest.approx(-100 + 60 / 1.1 + 60 / 1.21)
    assert internal_rate(flows) == pytest.approx((60 + (3600 + 24000) ** .5) / 200 - 1)
    assert payback(flows) == pytest.approx(1 + 40 / 60)
    assert main(["npv", str(FIXTURE)]) == 0
    assert "Simple payback: 1.67 periods" in capsys.readouterr().out


def test_no_payback_and_negative_irr():
    flows = [-100, 10, 10]
    assert payback(flows) is None
    assert internal_rate(flows) < 0


def test_bad_rows_reported(tmp_path, capsys):
    path = tmp_path / "bad.csv"
    path.write_text(FIXTURE.read_text() + "3,not-a-number,illustrative\n")
    assert main(["npv", str(path)]) == 1
    assert "Line 5:" in capsys.readouterr().out


@pytest.mark.parametrize("content,message", [
    ("period,cash_flow\n0,-100\n2,120\n", "consecutive"),
    ("period,cash_flow\n0,-100\n1,120\n1,20\n", "duplicate"),
    ("period,cash_flow\n0,-100\n1,120\n2,-10\n", "no later outflows"),
])
def test_ambiguous_cash_flows_refused(tmp_path, capsys, content, message):
    path = tmp_path / "flows.csv"
    path.write_text(content)
    assert main(["npv", str(path)]) == 2
    assert message in capsys.readouterr().err


def test_invalid_rate_refused(capsys):
    assert main(["npv", str(FIXTURE), "--rates", "nan"]) == 2
    assert "finite discount rates" in capsys.readouterr().err


def test_long_project_and_decimal_payback():
    flows = [-1] + [0.1] * 10
    assert payback(flows) == 10
    assert present_value([-100] + [1] * 360, 10) < 0
    assert present_value([-100, 1], -0.9999999999999999) > 0


def test_unresolvable_irr_is_refused():
    with pytest.raises(ValueError, match="too close"):
        internal_rate([-100, 1e-20])


def test_excess_cash_flow_precision_is_rejected(tmp_path, capsys):
    path = tmp_path / "precision.csv"
    path.write_text("period,cash_flow\n0,-0.300000000000000001\n1,0.3\n")
    assert main(["npv", str(path)]) == 2
    output = capsys.readouterr()
    assert "Line 2:" in output.err and "six decimal places" in output.err


def test_zero_rate_keeps_cents_across_large_cancelling_flows():
    flows = [-999999999999] + [0.01] * 1000 + [999999999999]
    assert present_value(flows, 0) == 10
