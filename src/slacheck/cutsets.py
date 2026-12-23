"""Smallest sets of outages that take the entrypoint down."""

from __future__ import annotations

import math
from collections.abc import Collection
from dataclasses import dataclass
from itertools import combinations
from typing import TYPE_CHECKING

from slacheck.availability import AvailabilityTopology, _compile

if TYPE_CHECKING:
    from slacheck.models import DependencyGraph

SET_LIMIT = 200_000


@dataclass(frozen=True)
class CutSet:
    """Services and common causes whose outages together take the entrypoint down.

    probability is the chance that all of them are down at the same time. For a
    member of a common cause it counts the outages of the service itself; those
    of the cause are a set of their own.
    """

    members: tuple[str, ...]
    probability: float


def _covers(sets: Collection[frozenset[int]], candidate: frozenset[int]) -> bool:
    """Whether one of the sets is contained in the candidate."""
    return any(
        frozenset(part) in sets
        for size in range(len(candidate) + 1)
        for part in combinations(candidate, size)
    )


def minimal_cut_sets(
    graph: DependencyGraph | AvailabilityTopology, max_size: int = 2,
) -> list[CutSet]:
    """Every minimal cut set of at most max_size members, most probable first.

    A set is minimal when the entrypoint survives if any one of its members is
    up. Read from the decision diagram, so no combination is tried one by one.
    """
    if isinstance(max_size, bool) or not isinstance(max_size, int) or not 1 <= max_size <= 3:
        raise ValueError("set the largest cut set to 1, 2 or 3 members.")
    topology = (
        graph if isinstance(graph, AvailabilityTopology)
        else AvailabilityTopology.from_dependency_graph(graph)
    )
    model = _compile(topology)
    nodes = model.diagram.nodes
    reachable = {model.root}
    for idx in range(model.root, 1, -1):
        if idx in reachable:
            reachable.update(nodes[idx][1:])
    # Children come before their parents. The empty set means "already down".
    cuts: dict[int, set[frozenset[int]]] = {0: {frozenset()}, 1: set()}
    total = 0
    for idx in sorted(reachable - {0, 1}):
        variable, down, up = nodes[idx]
        found = set(cuts[up])
        found.update(
            part | {variable} for part in cuts[down]
            if len(part) < max_size and not _covers(cuts[up], part)
        )
        total += len(found)
        if total > SET_LIMIT:
            raise ValueError(
                "too many cut sets; ask for smaller ones or split the topology into smaller "
                "commitment scopes."
            )
        cuts[idx] = found
    names = model.services + model.causes
    result = [
        CutSet(
            tuple(sorted(names[v] for v in cut)), math.prod(model.downtime[v] for v in cut),
        )
        for cut in cuts[model.root]
    ]
    return sorted(result, key=lambda cut: (-cut.probability, len(cut.members), cut.members))
