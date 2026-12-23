"""Minimal cut sets, against a search over every small combination of outages."""

import json
import math
import random
from itertools import combinations
from pathlib import Path

import pytest
from typer.testing import CliRunner

from slacheck import cutsets
from slacheck.availability import AvailabilityTopology
from slacheck.check_input import load_check_input
from slacheck.cli import app
from slacheck.cutsets import minimal_cut_sets
from test_quorum import random_topology

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
runner = CliRunner()


def works(topology, down):
    """Whether the entrypoint is up when exactly these services and causes are down."""
    down = set(down)
    down |= {m for cause in topology.common_causes if cause.name in down for m in cause.members}

    def up(name):
        callees = [(b, kind) for a, b, kind in topology.edges if a == name]
        spare = [up(b) for b, kind in callees if kind == "disjunctive"]
        return (
            name not in down
            and all(up(b) for b, kind in callees if kind == "conjunctive")
            and (not spare or sum(spare) >= topology.quorum.get(name, 1))
        )

    return up(topology.entrypoint)


def search(topology, size):
    names = [*topology.availability, *(cause.name for cause in topology.common_causes)]
    found = []
    for count in range(1, size + 1):
        for group in combinations(names, count):
            if not works(topology, group) and not any(cut <= set(group) for cut in found):
                found.append(set(group))
    return {tuple(sorted(cut)) for cut in found}


def test_matches_a_full_search_on_random_graphs():
    rng = random.Random(97)
    sizes = set()
    for _ in range(80):
        topology = random_topology(rng)
        for size in (1, 2, 3):
            cuts = minimal_cut_sets(topology, size)
            assert {cut.members for cut in cuts} == search(topology, size)
            assert len(cuts) == len({cut.members for cut in cuts})
            sizes |= {len(cut.members) for cut in cuts}
    assert sizes == {1, 2, 3}


def test_shop_with_its_two_replicas_in_one_zone():
    topology, _ = load_check_input(EXAMPLES / "shop-zones.yaml")
    cuts = {cut.members: cut.probability for cut in minimal_cut_sets(topology, 2)}
    assert set(cuts) == {
        ("frontend",), ("catalog",), ("cart",), ("checkout",), ("payment",), ("zone-a",),
        ("db-primary", "db-replica"),
    }
    assert cuts["zone-a",] == pytest.approx(0.0005)
    own = 1 - 0.999 / 0.9995
    assert cuts["db-primary", "db-replica"] == pytest.approx(own ** 2)


def test_two_of_three_fails_with_any_two():
    topology, _ = load_check_input(EXAMPLES / "quorum.yaml")
    cuts = minimal_cut_sets(topology, 3)
    assert [cut.members for cut in cuts] == [
        ("api",), ("db-1", "db-2"), ("db-1", "db-3"), ("db-2", "db-3"),
    ]
    assert math.isclose(cuts[1].probability, 0.005 ** 2, rel_tol=1e-9)


def test_the_command_lists_them():
    path = str(EXAMPLES / "quorum.yaml")
    text = runner.invoke(app, ["check", path, "--cut-sets", "2"])
    assert text.exit_code == 1
    assert "  db-1 + db-2: 0.0025%" in text.output
    data = json.loads(runner.invoke(
        app, ["check", path, "--cut-sets", "1", "--format", "json"]).output)
    assert data["checks"][0]["cut_sets"] == [
        {"members": ["api"], "probability": pytest.approx(0.0001)}]
    assert "cut_sets" not in json.loads(
        runner.invoke(app, ["check", path, "--format", "json"]).output)["checks"][0]
    assert runner.invoke(app, ["check", path, "--cut-sets", "4"]).exit_code == 2
    assert runner.invoke(app, ["check", path, "--cut-sets", "1", "--method", "v2"]).exit_code == 2


def test_a_long_list_is_cut_in_text(tmp_path):
    names = [f"s{i:02d}" for i in range(30)]
    path = tmp_path / "t.yaml"
    path.write_text(json.dumps({
        "entrypoint": "s00",
        "components": [{"name": n, "slo": {"availability_pct": 99.9}} for n in names],
        "edges": [{"source": "s00", "target": n} for n in names[1:]],
    }))
    result = runner.invoke(app, ["check", str(path), "--slo", "90", "--cut-sets", "1"])
    assert "and 10 less likely" in result.output


def test_no_cut_and_too_many(monkeypatch):
    names = ["a", "b", "c", "d"]
    topology = AvailabilityTopology(
        "a", dict.fromkeys(names, 99.0), [("a", n, "disjunctive") for n in names[1:]])
    assert [cut.members for cut in minimal_cut_sets(topology, 2)] == [("a",)]
    monkeypatch.setattr(cutsets, "SET_LIMIT", 2)
    with pytest.raises(ValueError, match="too many cut sets"):
        minimal_cut_sets(topology, 3)
    with pytest.raises(ValueError, match="1, 2 or 3"):
        minimal_cut_sets(topology, 0)
