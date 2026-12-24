# Check the arithmetic in a metric tree

**For** product teams reviewing a north star metric and the inputs they plan to move.

## The problem it solves

A metric tree can look persuasive while containing an input that has no effect on the top number. This tool checks a declared sum and product tree at its current values, then shows what a one-unit increase in each leaf would do to the root. It also prints a diagram people can discuss.

## Run it

The [YAML tree](../../examples/metric_tree.yaml) is illustrative, not a real company's data. It deliberately gives `vanity_signups` zero weight to show a disconnected input.

```
$ python -m decisionlab metric-tree examples/metric_tree.yaml
# Metric tree: useful_actions

Root value: 500

| Node | Parent | Rule | Value | Root change if +1 |
| --- | --- | --- | ---: | ---: |
| useful_actions | - | product | 500 | - |
| active_teams | useful_actions | sum | 100 | - |
| actions_per_team | useful_actions | input | 5 | 100 |
| self_serve_teams | active_teams | input | 80 | 5 |
| sales_led_teams | active_teams | input | 20 | 5 |
| vanity_signups | active_teams | input (weight 0) | 999 | 0 |

Inputs that cannot move root by +1: vanity_signups
```

The root is `(80 + 20 + 0 * 999) * 5 = 500`. One more self-serve team raises it by five. One more action per team raises it by 100. One more vanity signup leaves it at 500. The printed changes are arithmetic changes in this declared model, not measured product effects.

For a diagram, run the same input with `--format mermaid`:

```
$ python -m decisionlab metric-tree examples/metric_tree.yaml --format mermaid
flowchart TD
  node_useful_actions["useful_actions = 500"]
  node_active_teams["active_teams = 100"]
  node_actions_per_team["actions_per_team = 5"]
  node_self_serve_teams["self_serve_teams = 80"]
  node_sales_led_teams["sales_led_teams = 20"]
  node_vanity_signups["vanity_signups = 999"]
  node_useful_actions --> node_active_teams
  node_useful_actions --> node_actions_per_team
  node_active_teams --> node_self_serve_teams
  node_active_teams --> node_sales_led_teams
  node_active_teams -->|weight 0| node_vanity_signups
```

## Input and method

Use `root: ID` and a `nodes:` list. Each node needs a unique `id`. Non-root nodes need `parent: ID`. An internal node needs `op: sum` or `op: product`; a leaf needs a numeric `value`. A child of a sum may have a numeric `weight`, which defaults to one. Weights are not used under products. Inputs may have at most six decimal places and absolute value below one trillion. The parser accepts this restricted YAML shape with two-space indentation and full comment lines. It refuses tags, aliases, inline comments, repeated fields, cycles, orphan nodes and malformed numbers.

The tool evaluates the tree with exact fractions. It increases each leaf by one, recalculates the root, and flags a leaf when the root stays the same. This catches zero weights and, at the current values, product branches blocked by a zero sibling. [Amplitude's North Star guide](https://www.amplitude.com/books/north-star/about-north-star-framework) discusses inputs that teams can influence; this tool only checks the arithmetic relationship written in the file.

## What it does not do

- It does not prove that changing an input causes customer value or revenue to change. The tree is a model to test with data and experiments.
- It does not infer whether the units make sense together. Check that each sum combines like quantities and each product has a meaningful interpretation.
- A one-unit change is a local check at the supplied values. A leaf blocked by a zero sibling may matter after that sibling changes.
- The YAML reader handles the documented mapping and list form, not the full YAML language. It renders a diagram but does not host or draw it.
