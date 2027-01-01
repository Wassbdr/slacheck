"""slacheck against faultree, a general fault tree tool. Run with make bench-faultree.

The protocol was written before any result: same graphs, same inputs, the exact
answer from an independent source, and the result is published either way.
"""

from __future__ import annotations

import json
import math
import platform
import signal
import statistics
from collections.abc import Callable
from fractions import Fraction
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from typing import Any

import faultree
from scripts.bench import SEEDS, Case, availability, cases, oracle
from scripts.bench_extended import DERIVED, PUBLIC, public_cases

from slacheck.availability import check_availability

SIZES = (50, 100, 200)
CALLS = 5
LIMIT_S = 60
TOLERANCE = 1e-9  # percentage points
SLACHECK, FAULTREE, SHEET = "slacheck", "faultree", "Product of all services"
Answer = tuple[float, dict[str, float | None] | None]  # availability in %, thresholds in %


def fault_tree(case: Case) -> dict:
    """The graph as a fault tree: a service fails on its own, with one required callee, or
    with all of its alternatives. A shared service is written once, then referenced."""
    graph = case.graph
    written: set[str] = set()

    def node(name: str) -> dict:
        if name in written:
            return {"ref": name}
        written.add(name)
        edges = [e for e in graph.edges if e.source == name]
        q = (100 - availability(graph, name)) / 100
        if not edges:
            return {"id": name, "event_type": "basic", "prob": q, "children": []}
        children = [{"id": f"own:{name}", "event_type": "basic", "prob": q, "children": []}]
        children += [node(e.target) for e in edges if e.edge_type == "conjunctive"]
        spare = [node(e.target) for e in edges if e.edge_type == "disjunctive"]
        if spare:
            children.append({"id": f"alternatives:{name}", "gate": "AND", "children": spare})
        return {"id": name, "gate": "OR", "children": children}

    return node(graph.entrypoint)


def thresholds(case: Case, forced: dict[str, dict[str, float]]) -> dict[str, float | None]:
    """Minimum availability of each service from the top event with it down, then up."""
    budget = (100 - case.target) / 100
    result: dict[str, float | None] = {}
    for event, q in forced.items():
        down, up = float(q["true"]), float(q["false"])
        name = event.removeprefix("own:")
        if up > budget:
            result[name] = None
        elif down <= budget:
            result[name] = 0.0
        else:
            result[name] = 100 * (down - budget) / (down - up)
    return result


def run_slacheck(case: Case) -> Answer:
    result = check_availability(case.graph, case.target)
    return result.achievable_pct, result.thresholds_pct


def faultree_top(case: Case) -> Answer:
    """The fastest documented path of faultree: the probability alone, no expressions."""
    tree = fault_tree(case)
    compiled = faultree.compile_tree(tree, include_expressions=False)
    return 100 - 100 * float(faultree.quantify_compiled(compiled)[tree["id"]]), None


def faultree_full(case: Case) -> Answer:
    result = faultree.analyze(fault_tree(case))
    return 100 - 100 * float(result["Q"]), thresholds(case, result["conditional_Q"])


def product(case: Case) -> Answer:
    """What a spreadsheet does: multiply everything, alternatives included."""
    names = case.graph.components
    return 100 * math.prod(availability(case.graph, name) / 100 for name in names), None


def closed_form(case: Case) -> Answer:
    """Exact answer for generated graphs: a series of services and of pairs, in fractions."""
    spare = [e.target for e in case.graph.edges if e.edge_type == "disjunctive"]
    pairs = list(zip(spare[::2], spare[1::2], strict=True))
    up = {name: Fraction(availability(case.graph, name)) / 100 for name in case.graph.components}
    singles = [name for name in up if name not in spare]

    def total(values: dict[str, Fraction]) -> Fraction:
        result = Fraction(1)
        for name in singles:
            result *= values[name]
        for a, b in pairs:
            result *= 1 - (1 - values[a]) * (1 - values[b])
        return result

    goal = Fraction(case.target) / 100
    limits: dict[str, float | None] = {}
    for name in up:
        best, worst = (total({**up, name: Fraction(state)}) for state in (1, 0))
        if best < goal:
            limits[name] = None
        elif worst >= goal:
            limits[name] = 0.0
        else:
            limits[name] = float(100 * (goal - worst) / (best - worst))
    return float(100 * total(up)), limits


def enumerated(case: Case) -> Answer:
    """The oracle of make bench: every up/down state of at most 12 services."""
    result = oracle(case)
    assert result.failure is not None
    return 100 - 100 * result.failure, result.thresholds


def limited(run: Callable[[Case], Answer], case: Case) -> tuple[Answer | None, float]:
    """Median of five calls, or no answer after LIMIT_S seconds or an error of the tool."""
    def stop(*_: Any) -> None:
        raise TimeoutError

    times = []
    answer = None
    signal.signal(signal.SIGALRM, stop)
    for _ in range(CALLS):
        signal.alarm(LIMIT_S)
        start = perf_counter()
        try:
            answer = run(case)
        except (TimeoutError, RecursionError, MemoryError, ValueError):
            return None, math.inf
        finally:
            signal.alarm(0)
        times.append(1000 * (perf_counter() - start))
    return answer, statistics.median(times)


def same(a: float | None, b: float | None) -> bool:
    return a is b if a is None or b is None else abs(a - b) <= TOLERANCE


def measure(name: str, group: list[Case], truth: Callable[[Case], Answer]) -> list[dict]:
    rows = []
    tools = {SLACHECK: (run_slacheck, run_slacheck), FAULTREE: (faultree_top, faultree_full),
             SHEET: (product, product)}
    expected = [truth(case) for case in group]
    for tool, (light, full) in tools.items():
        row: dict = {"dataset": name, "tool": tool, "graphs": len(group), "answers": 0,
                     "availability": 0, "verdict": 0, "thresholds": 0,
                     "thresholds_total": sum(len(limits or {}) for _, limits in expected)}
        times, full_times = [], []
        for case, (value, limits) in zip(group, expected, strict=True):
            answer, ms = limited(light, case)
            detail, full_ms = (answer, ms) if light is full else limited(full, case)
            times.append(ms)
            full_times.append(full_ms)
            if answer is not None:
                row["answers"] += 1
                row["availability"] += same(answer[0], value)
                row["verdict"] += (answer[0] >= case.target) == (value >= case.target)
            if detail is not None and detail[1] is not None:
                row["thresholds"] += sum(
                    same(detail[1][service], limit) for service, limit in (limits or {}).items()
                )
        row["median_ms"] = statistics.median(times)
        row["median_full_ms"] = None if tool == SHEET else statistics.median(full_times)
        rows.append(row)
        print(json.dumps(row), flush=True)
    return rows


def ms(value: float | None) -> str:
    if value is None:
        return "not computed"
    if math.isinf(value):
        return f"over {LIMIT_S} s"
    return f"{value:.3g} ms" if value < 1000 else f"{value / 1000:.3g} s"


def processor() -> str:
    lines = Path("/proc/cpuinfo").read_text().splitlines()
    return next((x.split(":")[1].strip() for x in lines if x.startswith("model name")),
                platform.processor())


def main() -> None:
    small = [c for split, seeds in SEEDS.items() for seed in seeds for c in cases(split, seed)]
    groups: list[tuple[str, list[Case], Callable[[Case], Answer]]] = [
        ("Generated, 6 to 12 services", small, enumerated)]
    for name, root in (("Public applications", PUBLIC), ("Alibaba traces", DERIVED)):
        found = [c for path in sorted(root.glob("*.yaml")) for c in public_cases(path)]
        if found:
            groups.append((name, found, closed_form))
    for size in SIZES:
        groups.append((f"Generated, {size} services",
                       [c for split, seeds in SEEDS.items() for seed in seeds
                        for c in cases(split, seed, size)], closed_form))
    rows = [row for group in groups for row in measure(*group)]
    lines = [
        "# slacheck and faultree on the same graphs",
        "",
        "Regenerate with `make bench-faultree`.",
        "",
        f"slacheck {version('slacheck')}, faultree {version('faultree')}, "
        f"Python {platform.python_version()}, {processor()}.",
        "",
        "Both tools compute an exact answer from a decision diagram. faultree reads any fault",
        "tree; the graph is translated for it by `fault_tree()` in",
        "[the script](../scripts/bench_faultree.py). The last tool multiplies the availability",
        "of every service, as in a spreadsheet.",
        "",
        f"A value counts when it is within {TOLERANCE:g} percentage points of the reference:",
        "every state enumerated for the small graphs, a closed form in exact fractions for the",
        "others. The SLO values of all graphs are drawn at random.",
        *([] if any(DERIVED.glob("*.yaml")) else [
            "The Alibaba graphs need `make bench-data` (385 MB) and are not in this run."]),
        "",
        "| Graphs | Tool | Answers | Availability right | Verdict right | Thresholds right | "
        "Median time | With thresholds |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        n = row["graphs"]
        right = ("not computed" if row["tool"] == SHEET
                 else f"{row['thresholds']}/{row['thresholds_total']}")
        lines.append(
            f"| {row['dataset']} | {row['tool']} | {row['answers']}/{n} | "
            f"{row['availability']}/{n} | {row['verdict']}/{n} | {right} | "
            f"{ms(row['median_ms'])} | {ms(row['median_full_ms'])} |"
        )
    lines += [
        "",
        f"Time is the median over the graphs of the median of {CALLS} calls in Python, file",
        f"reading excluded. A call that takes more than {LIMIT_S} s counts as no answer.",
        "slacheck always computes the thresholds. For faultree, the first time is its fastest",
        "documented path, `compile_tree(include_expressions=False)` then",
        "`quantify_compiled`, which gives the probability alone; the second is `analyze`,",
        "which also gives what the thresholds need.",
        "",
    ]
    Path("benchmarks/faultree.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
