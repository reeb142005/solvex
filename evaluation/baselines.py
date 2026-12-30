"""Baseline solvers for comparing SolveX evaluation results."""

from time import perf_counter

from solvex.rules import RULES
from solvex.search import SearchResult
from solvex.state import EquationState, Status, Step, classify


def solve_fixed_order(
    initial: EquationState, max_steps: int = 50
) -> SearchResult:
    """Solve by repeatedly applying the first successor in fixed rule order."""
    if max_steps < 0:
        raise ValueError("max_steps must be non-negative")

    started_at = perf_counter()
    state = initial
    path: list[Step] = []
    nodes_generated = 1
    status = classify(state)

    while status is Status.UNSOLVED and len(path) < max_steps:
        next_transition = None
        for rule in RULES:
            if not rule.precondition(state):
                continue
            successors = rule.apply(state)
            if successors:
                next_transition = (rule, successors[0][0], successors[0][1])
                break

        if next_transition is None:
            break

        rule, next_state, explanation = next_transition
        path.append(
            Step(
                rule_name=rule.name,
                explanation=explanation,
                justification=rule.justification,
                before=state,
                after=next_state,
            )
        )
        nodes_generated += 1
        state = next_state
        status = classify(state)

    hit_limit = status is Status.UNSOLVED and len(path) >= max_steps
    return SearchResult(
        status=status,
        path=path,
        nodes_expanded=len(path),
        nodes_generated=nodes_generated,
        max_frontier=1,
        elapsed_ms=(perf_counter() - started_at) * 1000,
        strategy="fixed_order",
        hit_limit=hit_limit,
    )
