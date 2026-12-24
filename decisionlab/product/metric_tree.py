"""Check whether each declared input can change a north star metric at today's values."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation, localcontext
from fractions import Fraction
from pathlib import Path


TOOL = {
    "name": "metric-tree",
    "persona": "product",
    "title": "Check a metric tree's arithmetic",
    "summary": "Render a metric tree and flag inputs that cannot move its root",
    "doc": "docs/tools/metric-tree.md",
}

IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def read_tree(path):
    """Read a small, explicit YAML mapping and node list without YAML tags or aliases."""
    root, nodes, section, current, seen_nodes = None, [], None, None, False
    for line_number, text in enumerate(Path(path).read_text(encoding="utf-8-sig").splitlines(), 1):
        if not text.strip() or text.lstrip().startswith("#"):
            continue
        if "\t" in text:
            raise ValueError(f"line {line_number}: use spaces, not tabs")
        spaces = len(text) - len(text.lstrip(" "))
        body = text.strip()
        if spaces == 0:
            if body.startswith("root: ") and root is None:
                root = body[6:].strip()
                section = None
            elif body == "nodes:" and not seen_nodes:
                section = "nodes"
                seen_nodes = True
            else:
                raise ValueError(f"line {line_number}: expected root: ID or nodes:")
        elif spaces == 2 and body.startswith("- id: ") and section == "nodes":
            current = {"id": body[6:].strip()}
            nodes.append(current)
        elif spaces == 4 and section == "nodes" and current is not None:
            if ":" not in body:
                raise ValueError(f"line {line_number}: expected key: value")
            key, value = body.split(":", 1)
            if not IDENT.fullmatch(key) or not value.strip() or key in current:
                raise ValueError(f"line {line_number}: invalid or repeated node field")
            current[key] = value.strip()
        else:
            raise ValueError(f"line {line_number}: expected a node with two or four spaces")
        if "#" in body or any(mark in body for mark in ("!", "&", "*", "{", "[", "|", ">")):
            raise ValueError(f"line {line_number}: unsupported YAML syntax")
    if root is None or not nodes:
        raise ValueError("YAML needs root: ID and a nodes: list")
    return root, nodes


def number(value, field):
    try:
        parsed = Decimal(value)
    except (InvalidOperation, TypeError):
        raise ValueError(f"{field} must be a finite decimal number") from None
    if not parsed.is_finite() or parsed.copy_abs() >= Decimal("1000000000000") or parsed.as_tuple().exponent < -6:
        raise ValueError(f"{field} must be finite, below 1 trillion and have at most six decimal places")
    return Fraction(parsed)


def validate(root, raw_nodes):
    if not IDENT.fullmatch(root):
        raise ValueError("root must be a simple identifier")
    if len(raw_nodes) > 100:
        raise ValueError("tree has more than 100 nodes")
    nodes = {}
    for raw in raw_nodes:
        if set(raw) - {"id", "parent", "op", "value", "weight"}:
            raise ValueError(f"unknown field on node {raw.get('id')!r}")
        node_id = raw.get("id")
        if not IDENT.fullmatch(node_id) or node_id in nodes:
            raise ValueError(f"invalid or duplicate node ID {node_id!r}")
        nodes[node_id] = dict(raw)
    if root not in nodes or "parent" in nodes[root]:
        raise ValueError("root must name a node without a parent")
    children = {node_id: [] for node_id in nodes}
    for node_id, node in nodes.items():
        if node_id == root:
            continue
        parent = node.get("parent")
        if parent not in nodes or parent == node_id:
            raise ValueError(f"{node_id}: parent must name another node")
        children[parent].append(node_id)
    for node_id, node in nodes.items():
        if children[node_id]:
            if node.get("op") not in ("sum", "product") or "value" in node:
                raise ValueError(f"{node_id}: internal node needs sum or product and no value")
        elif "value" not in node or "op" in node:
            raise ValueError(f"{node_id}: leaf needs a value and no op")
        if "value" in node:
            node["value"] = number(node["value"], f"{node_id}.value")
        if "weight" in node:
            node["weight"] = number(node["weight"], f"{node_id}.weight")
            if node_id == root or nodes[node["parent"]].get("op") != "sum":
                raise ValueError(f"{node_id}: weight is only allowed under sum")
    visited, active = set(), set()
    def walk(node_id):
        if node_id in active:
            raise ValueError("tree contains a cycle")
        if node_id in visited:
            return
        active.add(node_id)
        for child in children[node_id]:
            walk(child)
        active.remove(node_id)
        visited.add(node_id)
    walk(root)
    if len(visited) != len(nodes):
        raise ValueError("all nodes must connect to root")
    return nodes, children


def values(root, nodes, children, override=None):
    result = {}
    def compute(node_id):
        node = nodes[node_id]
        if not children[node_id]:
            value = override[1] if override and override[0] == node_id else node["value"]
        elif node["op"] == "sum":
            value = sum((compute(child) * nodes[child].get("weight", 1) for child in children[node_id]), Fraction(0))
        else:
            value = Fraction(1)
            for child in children[node_id]:
                value *= compute(child)
        result[node_id] = value
        return value
    compute(root)
    return result


def effects(root, nodes, children):
    baseline = values(root, nodes, children)[root]
    return {node_id: values(root, nodes, children, (node_id, node["value"] + 1))[root] - baseline
            for node_id, node in nodes.items() if not children[node_id]}


def show(value):
    if value.denominator == 1:
        return str(value.numerator)
    with localcontext() as context:
        context.prec = max(28, len(str(abs(value.numerator))) + value.denominator.bit_length() + 5)
        rendered = format(Decimal(value.numerator) / Decimal(value.denominator), "f")
    return rendered.rstrip("0").rstrip(".") if "." in rendered else rendered


def add_arguments(parser):
    parser.add_argument("file", help="YAML metric tree")
    parser.add_argument("--format", choices=("markdown", "mermaid"), default="markdown")


def run(args):
    root, raw_nodes = read_tree(args.file)
    nodes, children = validate(root, raw_nodes)
    totals = values(root, nodes, children)
    delta = effects(root, nodes, children)
    frozen = sorted(node_id for node_id, change in delta.items() if change == 0)
    if args.format == "mermaid":
        print("flowchart TD")
        for node_id in nodes:
            print(f'  node_{node_id}["{node_id} = {show(totals[node_id])}"]')
        for node_id, node in nodes.items():
            if "parent" in node:
                weight = node.get("weight", 1)
                edge = f" -->|weight {show(weight)}| " if weight != 1 else " --> "
                print(f"  node_{node['parent']}{edge}node_{node_id}")
    else:
        print(f"# Metric tree: {root}\n")
        print(f"Root value: {show(totals[root])}\n")
        print("| Node | Parent | Rule | Value | Root change if +1 |")
        print("| --- | --- | --- | ---: | ---: |")
        for node_id, node in nodes.items():
            rule = node.get("op", "input")
            if "weight" in node:
                rule += f" (weight {show(node['weight'])})"
            print(f"| {node_id} | {node.get('parent', '-')} | {rule} | {show(totals[node_id])} | "
                  f"{show(delta[node_id]) if node_id in delta else '-'} |")
        print("\nInputs that cannot move root by +1: " + (", ".join(frozen) if frozen else "none"))
