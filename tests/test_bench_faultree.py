"""The translation to a fault tree, on cases worked out by hand."""

import pytest

pytest.importorskip("faultree")

from scripts.bench import SEEDS, Case, cases
from scripts.bench_faultree import (
    closed_form,
    enumerated,
    faultree_full,
    faultree_top,
    run_slacheck,
)

from slacheck.models import Component, DependencyEdge, DependencyGraph, SloValues


def case(values, links, target=90.0):
    return Case("hand", DependencyGraph(
        entrypoint="web",
        components={n: Component(name=n, slo=SloValues(availability_pct=v))
                    for n, v in values.items()},
        edges=[DependencyEdge(source=a, target=b, edge_type=kind) for a, b, kind in links],
    ), target)


@pytest.mark.parametrize("values, links, expected", [
    # both needed
    ({"web": 99, "db": 98}, [("web", "db", "conjunctive")], 99 * 0.98),
    # one of two is enough
    ({"web": 99, "a": 90, "b": 80}, [("web", "a", "disjunctive"), ("web", "b", "disjunctive")],
     99 * (1 - 0.1 * 0.2)),
    # the shared database counts once: 100 * 0.95 * (1 - 0.1 * 0.1), not 0.95 twice
    ({"web": 100, "a": 90, "b": 90, "db": 95},
     [("web", "a", "disjunctive"), ("web", "b", "disjunctive"),
      ("a", "db", "conjunctive"), ("b", "db", "conjunctive")], 95 * (1 - 0.1 * 0.1)),
])
def test_both_tools_give_the_answer_found_by_hand(values, links, expected):
    graph = case(values, links)
    for run in (run_slacheck, faultree_top, faultree_full, enumerated):
        assert run(graph)[0] == pytest.approx(expected, abs=1e-9), run.__name__


def test_thresholds_and_references_agree():
    for split, seeds in SEEDS.items():
        for graph in cases(split, seeds[0])[:3]:
            value, limits = closed_form(graph)
            for run in (enumerated, run_slacheck, faultree_full):
                got, thresholds = run(graph)
                assert got == pytest.approx(value, abs=1e-9)
                assert thresholds == pytest.approx(limits, abs=1e-9)
