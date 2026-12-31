"""Comparable SolveX evaluation baselines."""

from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter
from typing import Callable

import sympy
from sympy.polys.polyerrors import PolynomialError

from solvex.parser import ParseError, parse_equation
from solvex.rules import RULES
from solvex.search import SearchResult, solve
from solvex.state import EquationState, Status, Step, classify
from solvex.verifier import check_step, verify_result


@dataclass(frozen=True)
class BaselineResult:
    """Contain a baseline answer, transitions, timing, and validation details."""

    final_answer: str | None
    steps: list[tuple[str, str]]
    seconds: float
    status: str
    step_validity: list[bool] = field(default_factory=list)
    message: str | None = None
    skipped: bool = False
    model_name: str | None = None
    model_date: str | None = None
    nodes_expanded: int | None = None
    unverified_outputs_shown: int = 0


def _step_strings(path: list[Step]) -> list[tuple[str, str]]:
    """Format a path as the common before/after string pairs."""
    return [(step.before.pretty(), step.after.pretty()) for step in path]


def _measure_step_validity(steps: list[tuple[str, str]]) -> list[bool]:
    """Check all baseline transitions using the independent step verifier."""
    validity = []
    for before_text, after_text in steps:
        try:
            before = parse_equation(before_text)
            after = parse_equation(after_text)
        except ParseError:
            validity.append(False)
            continue
        validity.append(check_step(before, after).ok)
    return validity


def _make_result(
    initial: EquationState, result: SearchResult, seconds: float
) -> BaselineResult:
    """Convert a SolveX search result to the common benchmark shape."""
    proposed_steps = _step_strings(result.path)
    step_validity = [
        check_step(step.before, step.after).ok for step in result.path
    ]
    verification = verify_result(initial, result)
    if not verification.ok:
        return BaselineResult(
            final_answer=None,
            steps=[],
            seconds=seconds,
            status="refused_unverified",
            step_validity=step_validity,
            message="SolveX refused to show an unverified search result.",
            nodes_expanded=(
                result.nodes_expanded
                if result.strategy in ("astar", "bfs", "greedy")
                else None
            ),
        )

    steps = proposed_steps
    final_state = result.path[-1].after if result.path else initial
    answer = None
    if result.status is Status.SOLVED:
        if final_state.solutions is not None:
            answer = "{" + ", ".join(str(root) for root in final_state.solutions) + "}"
        else:
            value = (
                final_state.rhs
                if final_state.lhs == final_state.var
                else final_state.lhs
            )
            answer = str(value)
    message = "Search reached its node limit." if result.hit_limit else None
    return BaselineResult(
        final_answer=answer,
        steps=steps,
        seconds=seconds,
        status=result.status.value,
        step_validity=step_validity,
        message=message,
        nodes_expanded=(
            result.nodes_expanded
            if result.strategy in ("astar", "bfs", "greedy")
            else None
        ),
    )


def _run_solvex(
    problem_text: str,
    solver: Callable[[EquationState], SearchResult],
) -> BaselineResult:
    """Run one native solver and convert parse failures to result values."""
    started_at = perf_counter()
    try:
        initial = parse_equation(problem_text)
    except ParseError as error:
        return BaselineResult(
            final_answer=None,
            steps=[],
            seconds=perf_counter() - started_at,
            status="invalid",
            message=str(error),
        )
    return _make_result(initial, solver(initial), perf_counter() - started_at)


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
        try:
            is_quadratic = (
                sympy.Poly(state.lhs - state.rhs, state.var).degree() == 2
            )
        except PolynomialError:
            is_quadratic = False
        if is_quadratic:
            priority = (
                "zero_product_property",
                "factor_quadratic",
                "distribute_brackets",
                "combine_like_terms",
                "clear_fractions",
                "move_all_terms_left",
                "quadratic_discriminant",
                "quadratic_formula",
            )
            ordered_rules = sorted(
                RULES,
                key=lambda rule: (
                    priority.index(rule.name)
                    if rule.name in priority
                    else len(priority)
                ),
            )
        else:
            ordered_rules = RULES
        for rule in ordered_rules:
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


class AStarBaseline:
    """Run the verified SolveX system using A* search."""

    def run(self, problem_text: str) -> BaselineResult:
        """Solve problem_text with A* and return the shared result shape."""
        return _run_solvex(
            problem_text, lambda initial: solve(initial, strategy="astar")
        )


class BFSBaseline:
    """Run the verified SolveX system using breadth-first search."""

    def run(self, problem_text: str) -> BaselineResult:
        """Solve problem_text with BFS and return the shared result shape."""
        return _run_solvex(
            problem_text, lambda initial: solve(initial, strategy="bfs")
        )


class GreedyBaseline:
    """Run the verified SolveX system using greedy search."""

    def run(self, problem_text: str) -> BaselineResult:
        """Solve problem_text with greedy search and return the shared result."""
        return _run_solvex(
            problem_text, lambda initial: solve(initial, strategy="greedy")
        )


class FixedOrderBaseline:
    """Run the deterministic no-search rule solver."""

    def __init__(self, max_steps: int = 50) -> None:
        """Create a fixed-order solver with a finite step limit."""
        self._max_steps = max_steps

    def run(self, problem_text: str) -> BaselineResult:
        """Solve problem_text by applying the first available rule."""
        return _run_solvex(
            problem_text,
            lambda initial: solve_fixed_order(initial, max_steps=self._max_steps),
        )
