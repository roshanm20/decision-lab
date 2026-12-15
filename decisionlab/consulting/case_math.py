"""Practise case interview calculations with timed, repeatable drills."""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from itertools import cycle, islice, repeat

TOOL = {
    "name": "case-math",
    "persona": "consulting",
    "title": "Timed case interview maths",
    "summary": "Generates repeatable interview drills on percentages, growth, break-even and market sizing, with worked answers.",
    "doc": "docs/tools/case-math.md",
}


@dataclass(frozen=True)
class Drill:
    question: str
    answer: str


def percentage(rng: random.Random) -> Drill:
    total = rng.randrange(240, 2420, 20)
    rate = rng.choice((5, 10, 15, 20, 25, 35, 45))
    amount = total * rate // 100
    return Drill(
        f"A store received {total:,} orders, of which {rate}% came from new customers. How many orders was that?",
        f"{amount:,} orders. {total:,} * {rate} / 100.",
    )


def growth(rng: random.Random) -> Drill:
    before = rng.randrange(600, 5100, 100)
    rate = rng.choice((-25, -20, -12, -8, 8, 12, 15, 20, 25))
    after = before * (100 + rate) // 100
    return Drill(
        f"Sales moved from {before:,} to {after:,} units year over year. What was the percentage change?",
        f"{rate:+d}%. ({after:,} - {before:,}) / {before:,} * 100.",
    )


def break_even(rng: random.Random) -> Drill:
    fixed = rng.randrange(3000, 15500, 500)
    variable = rng.choice((40, 50, 60, 80, 100, 120))
    margin = rng.choice((25, 30, 40, 50, 60, 75))
    price = variable + margin
    units = (fixed + margin - 1) // margin
    return Drill(
        f"Monthly fixed costs are INR {fixed:,}. Price is INR {price:,} per unit and variable cost is "
        f"INR {variable:,} per unit. What is the minimum number of whole units to sell per month to avoid a loss?",
        f"{units:,} units per month. Divide {fixed:,} by ({price:,} - {variable:,}) and round up to a whole unit.",
    )


def market_sizing(rng: random.Random) -> Drill:
    households = rng.randrange(20000, 125000, 5000)
    share = rng.choice((5, 10, 15, 20, 25, 30, 40))
    packs = rng.choice((2, 3, 4, 5))
    buyers = households * share // 100
    annual_packs = buyers * packs * 12
    return Drill(
        f"A town has {households:,} households. Each month {share}% buy an average of {packs} packs each. "
        "How many packs do households buy per year if this pattern holds?",
        f"{annual_packs:,} packs per year. {households:,} * {share} / 100 = {buyers:,} buying households per month. "
        f"Multiply by {packs} packs and 12 months.",
    )


TOPICS = {
    "percentages": percentage,
    "growth": growth,
    "break-even": break_even,
    "market-sizing": market_sizing,
}


def make_drills(seed: int, count: int, topic: str) -> list[Drill]:
    rng = random.Random(seed)
    builders = cycle(TOPICS.values()) if topic == "mixed" else repeat(TOPICS[topic])
    return [build(rng) for build in islice(builders, count)]


def add_arguments(parser):
    parser.add_argument("--topic", choices=("mixed", *TOPICS), default="mixed", help="default: mixed")
    parser.add_argument("--count", type=int, default=8, help="number of questions (default: 8)")
    parser.add_argument("--seconds-per-question", type=int, default=30, help="time budget per question (default: 30)")
    parser.add_argument("--seed", type=int, help="repeat the same set with this seed")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--answers", action="store_true", help="print the worked answer key")
    mode.add_argument("--timed", action="store_true", help="time the set and reveal answers when you press Enter")


def run(args):
    if args.count < 1:
        raise ValueError("--count must be at least 1")
    if args.seconds_per_question < 1:
        raise ValueError("--seconds-per-question must be at least 1")

    seed = args.seed if args.seed is not None else random.SystemRandom().getrandbits(32)
    drills = make_drills(seed, args.count, args.topic)
    budget = args.count * args.seconds_per_question
    print(f"Case maths | seed {seed} | topic {args.topic}")
    print(f"Time target: {budget} s ({args.seconds_per_question} s per question)")
    print("\nQuestions (illustrative)")
    for index, drill in enumerate(drills, start=1):
        print(f"{index}. {drill.question}")

    if args.timed:
        start = time.perf_counter()
        try:
            input("\nTimer running. Press Enter when you finish.\n")
        except EOFError:
            raise ValueError("--timed needs input so you can press Enter to finish") from None
        print(f"Elapsed: {time.perf_counter() - start:.1f} s (target: {budget} s)")

    if args.answers or args.timed:
        print("\nWorked answers")
        for index, drill in enumerate(drills, start=1):
            print(f"{index}. {drill.answer}")
