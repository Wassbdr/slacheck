"""Quorums: a caller that needs k of its n disjunctive callees."""

import math
import random
from dataclasses import replace
from itertools import product
from pathlib import Path

import pytest
from typer.testing import CliRunner

from slacheck.availability import AvailabilityTopology, CommonCause, check_availability
from slacheck.check_input import load_check_input
from slacheck.cli import app
from slacheck.envelope.v2.evaluate_v2 import evaluate_v2
from slacheck.models import Component, DependencyEdge, DependencyGraph, SloValues
from slacheck.repair import apply_repair, joint_repair

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "quorum.yaml"
runner = CliRunner()


def enumerate_failure(topology):
    """Failure probability over every up/down state of the services and causes."""
    names = list(topology.availability)
    causes = list(topology.common_causes)
    callees = {name: ([], []) for name in names}
    for a, b, kind in topology.edges:
        callees[a][kind == "disjunctive"].append(b)
    own = {}
    for name in names:
        factor = math.prod(c.availability_pct / 100 for c in causes if name in c.members)
        own[name] = topology.availability[name] / 100 / factor
    failed = []
    for state in product((False, True), repeat=len(names) + len(causes)):
        up = dict(zip(names, state, strict=False))
        cause_up = state[len(names):]
        weight = math.prod(own[n] if up[n] else 1 - own[n] for n in names) * math.prod(
            c.availability_pct / 100 if ok else 1 - c.availability_pct / 100
            for c, ok in zip(causes, cause_up, strict=True)
        )

        def works(name, up=up, cause_up=cause_up):
            needed, alternatives = callees[name]
            return (
                up[name]
                and all(ok for c, ok in zip(causes, cause_up, strict=True) if name in c.members)
                and all(works(child) for child in needed)
                and (not alternatives
                     or sum(map(works, alternatives)) >= topology.quorum.get(name, 1))
            )

        if not works(topology.entrypoint):
            failed.append(weight)
    return math.fsum(failed)


def random_topology(rng):
    """A small graph with shared services, quorums and sometimes a zone."""
    names = [f"s{i}" for i in range(rng.randint(4, 8))]
    edges = []
    for i, name in enumerate(names[1:], 1):
        kind = rng.choice(("conjunctive", "disjunctive", "disjunctive"))
        for parent in rng.sample(names[:i], min(i, rng.randint(1, 3))):
            edges.append((parent, name, kind))
    groups = {name: [b for a, b, kind in edges if a == name and kind == "disjunctive"]
              for name in names}
    quorum = {name: rng.randint(1, len(group)) for name, group in groups.items() if group}
    causes = ()
    if rng.random() < 0.5:
        causes = (CommonCause("zone", 98.0, tuple(rng.sample(names[1:], 2))),)
    availability = {name: rng.uniform(80, 97) for name in names}
    return AvailabilityTopology(names[0], availability, edges, causes, quorum)


def test_matches_enumeration_on_random_graphs():
    rng = random.Random(20261223)
    quorums = 0
    for _ in range(60):
        topology = random_topology(rng)
        quorums += any(1 < count for count in topology.quorum.values())
        failure = enumerate_failure(topology)
        result = check_availability(topology, 90)
        assert result.achievable_pct == pytest.approx(100 - 100 * failure, abs=1e-9)
        if topology.common_causes:
            continue
        for name, threshold in result.thresholds_pct.items():
            if threshold:
                moved = {**topology.availability, name: threshold}
                at_threshold = enumerate_failure(replace(topology, availability=moved))
                assert at_threshold == pytest.approx(0.1, abs=1e-9)
    assert quorums >= 20


def test_two_of_three_by_hand():
    topology, target = load_check_input(EXAMPLE)
    p = 0.995
    expected = 0.9999 * (p ** 3 + 3 * p ** 2 * (1 - p))
    result = check_availability(topology, target)
    assert result.achievable_pct == pytest.approx(100 * expected, abs=1e-10)
    assert not result.feasible
    # one replica being enough would hide the problem
    assert check_availability(replace(topology, quorum={}), target).feasible


def test_a_quorum_of_everyone_is_the_same_as_required():
    names = ["a", "b", "c", "d"]
    availability = dict.fromkeys(names, 99.0)
    every = AvailabilityTopology(
        "a", availability, [("a", n, "disjunctive") for n in names[1:]], quorum={"a": 3},
    )
    series = AvailabilityTopology("a", availability, [("a", n, "conjunctive") for n in names[1:]])
    assert check_availability(every, 97) == check_availability(series, 97)


def test_a_large_quorum_stays_small():
    names = [f"r{i}" for i in range(100)]
    topology = AvailabilityTopology(
        "api", {"api": 100.0, **dict.fromkeys(names, 90.0)},
        [("api", name, "disjunctive") for name in names], quorum={"api": 80},
    )
    expected = math.fsum(math.comb(100, k) * 0.9 ** k * 0.1 ** (100 - k) for k in range(80, 101))
    assert check_availability(topology, 99).achievable_pct == pytest.approx(100 * expected)


def test_joint_repair_keeps_the_quorum():
    topology, target = load_check_input(EXAMPLE)
    repair = joint_repair(topology, target)
    assert repair is not None and repair.changes
    fixed = apply_repair(topology, repair)
    assert fixed.quorum == {"api": 2}
    assert check_availability(fixed, target).feasible


def test_the_python_model_carries_it():
    graph = DependencyGraph(
        entrypoint="api",
        components={
            name: Component(name=name, slo=SloValues(availability_pct=99.0),
                            quorum=2 if name == "api" else 1)
            for name in ("api", "x", "y", "z")
        },
        edges=[DependencyEdge(source="api", target=n, edge_type="disjunctive") for n in "xyz"],
    )
    p = 0.99
    assert check_availability(graph, 90).achievable_pct == pytest.approx(
        100 * p * (p ** 3 + 3 * p ** 2 * (1 - p)))
    with pytest.raises(ValueError, match="only the exact method"):
        evaluate_v2(graph)


@pytest.mark.parametrize("quorum, message", [
    ("0", "from 1 to 3"), ("4", "from 1 to 3"), ("true", "from 1 to 3"), ("two", "from 1 to 3"),
    ("1.5", "from 1 to 3"),
])
def test_a_wrong_quorum_is_refused(tmp_path, quorum, message):
    path = tmp_path / "t.yaml"
    path.write_text(EXAMPLE.read_text().replace("quorum: 2\n", f"quorum: {quorum}\n"))
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 2
    assert message in " ".join(result.output.replace("│", " ").split())


def test_a_quorum_without_alternatives_is_refused(tmp_path):
    path = tmp_path / "t.yaml"
    path.write_text(EXAMPLE.read_text().replace("disjunctive }", "conjunctive }"))
    result = runner.invoke(app, ["check", str(path)])
    assert result.exit_code == 2
    assert "remove quorum" in " ".join(result.output.replace("│", " ").split())
    # the default may be written on any service
    path.write_text(path.read_text().replace("quorum: 2\n", "quorum: 1\n"))
    assert runner.invoke(app, ["check", str(path), "--slo", "90"]).exit_code == 0


@pytest.mark.parametrize("option", [["--method", "v1"], ["--method", "v2"], ["--both"]])
def test_the_paper_methods_refuse_a_quorum(option):
    result = runner.invoke(app, ["check", str(EXAMPLE), *option])
    assert result.exit_code == 2
    assert "only the exact method" in " ".join(result.output.replace("│", " ").split())
