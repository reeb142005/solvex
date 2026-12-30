"""Graph search over verified algebra transformation rules."""

import heapq
from collections import deque
from dataclasses import dataclass
from itertools import count
from time import perf_counter
from typing import Literal

import solvex.heuristic as heuristic
import solvex.rules as rules
from solvex.state import EquationState, Status, Step, classify

SearchStrategy = Literal["bfs", "astar", "greedy"]


@dataclass(frozen=True)
class SearchResult:
    """Contain a search outcome, path, and basic search statistics."""

    status: Status
    path: list[Step]
    nodes_expanded: int
    nodes_generated: int
    max_frontier: int
    elapsed_ms: float
    strategy: str
    hit_limit: bool


def _rebuild_path(
    goal: EquationState, parents: dict[EquationState, Step]
) -> list[Step]:
    """Reconstruct the ordered steps leading to a popped goal."""
    path = []
    current = goal
    while current in parents:
        step = parents[current]
        path.append(step)
        current = step.before
    path.reverse()
    return path


def _result(
    status: Status,
    path: list[Step],
    nodes_expanded: int,
    nodes_generated: int,
    max_frontier: int,
    started_at: float,
    strategy: str,
    hit_limit: bool = False,
) -> SearchResult:
    """Build a result with elapsed wall-clock time."""
    return SearchResult(
        status=status,
        path=path,
        nodes_expanded=nodes_expanded,
        nodes_generated=nodes_generated,
        max_frontier=max_frontier,
        elapsed_ms=(perf_counter() - started_at) * 1000,
        strategy=strategy,
        hit_limit=hit_limit,
    )


def solve(
    initial: EquationState,
    strategy: SearchStrategy = "astar",
    max_nodes: int = 20000,
) -> SearchResult:
    """Search for a terminal state; max_nodes caps non-goal expansions."""
    if strategy not in ("bfs", "astar", "greedy"):
        raise ValueError("strategy must be 'bfs', 'astar', or 'greedy'")
    if max_nodes < 0:
        raise ValueError("max_nodes must be non-negative")

    started_at = perf_counter()
    best_g = {initial: 0}
    parents: dict[EquationState, Step] = {}
    nodes_expanded = 0
    nodes_generated = 1
    max_frontier = 1

    if strategy == "bfs":
        frontier = deque([(initial, 0)])
        while frontier:
            state, g = frontier.popleft()
            if best_g.get(state) != g:
                continue

            status = classify(state)
            if status is not Status.UNSOLVED:
                return _result(
                    status,
                    _rebuild_path(state, parents),
                    nodes_expanded,
                    nodes_generated,
                    max_frontier,
                    started_at,
                    strategy,
                )
            if nodes_expanded >= max_nodes:
                return _result(
                    Status.UNSOLVED,
                    [],
                    nodes_expanded,
                    nodes_generated,
                    max_frontier,
                    started_at,
                    strategy,
                    hit_limit=True,
                )

            nodes_expanded += 1
            for rule, next_state, explanation in rules.applicable_successors(state):
                nodes_generated += 1
                if next_state in best_g:
                    continue
                next_g = g + 1
                best_g[next_state] = next_g
                parents[next_state] = Step(
                    rule.name, explanation, rule.justification, state, next_state
                )
                frontier.append((next_state, next_g))
            max_frontier = max(max_frontier, len(frontier))

        return _result(
            Status.UNSOLVED,
            [],
            nodes_expanded,
            nodes_generated,
            max_frontier,
            started_at,
            strategy,
        )

    tie_breaker = count()
    initial_h = heuristic.estimate(initial)
    initial_priority = initial_h
    frontier_heap = [(initial_priority, next(tie_breaker), 0, initial)]

    while frontier_heap:
        _, _, g, state = heapq.heappop(frontier_heap)
        if best_g.get(state) != g:
            continue

        status = classify(state)
        if status is not Status.UNSOLVED:
            return _result(
                status,
                _rebuild_path(state, parents),
                nodes_expanded,
                nodes_generated,
                max_frontier,
                started_at,
                strategy,
            )
        if nodes_expanded >= max_nodes:
            return _result(
                Status.UNSOLVED,
                [],
                nodes_expanded,
                nodes_generated,
                max_frontier,
                started_at,
                strategy,
                hit_limit=True,
            )

        nodes_expanded += 1
        for rule, next_state, explanation in rules.applicable_successors(state):
            nodes_generated += 1
            next_g = g + 1
            previous_g = best_g.get(next_state)
            if previous_g is not None and next_g >= previous_g:
                continue

            best_g[next_state] = next_g
            parents[next_state] = Step(
                rule.name, explanation, rule.justification, state, next_state
            )
            estimate = heuristic.estimate(next_state)
            priority = next_g + estimate if strategy == "astar" else estimate
            heapq.heappush(
                frontier_heap,
                (priority, next(tie_breaker), next_g, next_state),
            )
            max_frontier = max(max_frontier, len(frontier_heap))

    return _result(
        Status.UNSOLVED,
        [],
        nodes_expanded,
        nodes_generated,
        max_frontier,
        started_at,
        strategy,
    )
