from pathlib import Path
from fractions import Fraction

import pytest

from decisionlab.cli import main
from decisionlab.product.metric_tree import effects, number, read_tree, show, validate, values


FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "metric_tree.yaml"


def test_hand_worked_root_and_input_effects():
    root, raw = read_tree(FIXTURE)
    nodes, children = validate(root, raw)
    totals = values(root, nodes, children)
    delta = effects(root, nodes, children)
    assert totals["active_teams"] == 100  # 80 + 20 + 0 * 999
    assert totals[root] == 500  # 100 teams * 5 actions per team
    assert delta == {"actions_per_team": 100, "self_serve_teams": 5,
                     "sales_led_teams": 5, "vanity_signups": 0}


def test_zero_product_sibling_blocks_a_leaf():
    root = "total"
    nodes, children = validate(root, [
        {"id": "total", "op": "product"},
        {"id": "zero", "parent": "total", "value": "0"},
        {"id": "other", "parent": "total", "value": "10"},
    ])
    assert effects(root, nodes, children)["other"] == 0
    assert effects(root, nodes, children)["zero"] == 10


def test_cli_markdown_and_mermaid(capsys):
    assert main(["metric-tree", str(FIXTURE)]) == 0
    output = capsys.readouterr().out
    assert "Root value: 500" in output
    assert "vanity_signups | active_teams | input (weight 0) | 999 | 0" in output
    assert "Inputs that cannot move root by +1: vanity_signups" in output
    assert main(["metric-tree", str(FIXTURE), "--format", "mermaid"]) == 0
    output = capsys.readouterr().out
    assert "flowchart TD" in output
    assert "node_active_teams -->|weight 0| node_vanity_signups" in output


def test_reserved_mermaid_word_is_only_a_label(capsys, tmp_path):
    path = tmp_path / "reserved.yaml"
    path.write_text("root: end\nnodes:\n  - id: end\n    value: 1\n", encoding="utf-8")
    assert main(["metric-tree", str(path), "--format", "mermaid"]) == 0
    assert 'node_end["end = 1"]' in capsys.readouterr().out


def test_tiny_product_formats_without_rounding():
    # 1 / 2**120 = 5**120 / 10**120, a terminating 120-place decimal.
    expected = "0." + str(5 ** 120).zfill(120)
    assert show(Fraction(1, 2 ** 120)) == expected


def test_huge_exponent_has_clear_error():
    with pytest.raises(ValueError, match="below 1 trillion"):
        number("1e1000000", "leaf.value")


@pytest.mark.parametrize("raw,message", [
    ([{"id": "total", "op": "sum"}, {"id": "x", "parent": "bad", "value": "1"}], "parent"),
    ([{"id": "total", "op": "sum"}, {"id": "total", "parent": "total", "value": "1"}], "duplicate"),
    ([{"id": "total", "op": "sum"}, {"id": "x", "parent": "total", "value": "nan"}], "finite"),
    ([{"id": "total", "op": "sum"}, {"id": "x", "parent": "total", "value": "1", "op": "sum"}], "leaf"),
    ([{"id": "total", "op": "product"}, {"id": "x", "parent": "total", "value": "1", "weight": "0"}], "weight"),
])
def test_bad_tree_is_refused(raw, message):
    with pytest.raises(ValueError, match=message):
        validate("total", raw)


def test_unsupported_yaml_has_line_number(tmp_path, capsys):
    path = tmp_path / "bad.yaml"
    path.write_text("root: total\nnodes:\n  - id: total\n    value: !run code\n", encoding="utf-8")
    assert main(["metric-tree", str(path)]) == 2
    assert "line 4: unsupported YAML syntax" in capsys.readouterr().err


def test_duplicate_node_section_is_refused(tmp_path, capsys):
    path = tmp_path / "duplicate.yaml"
    path.write_text("root: total\nnodes:\n  - id: total\n    value: 1\nnodes:\n", encoding="utf-8")
    assert main(["metric-tree", str(path)]) == 2
    assert "line 5: expected root: ID or nodes:" in capsys.readouterr().err
