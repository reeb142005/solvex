"""Tests for heuristic feature counts and empirical admissibility."""

import random

import pytest
import sympy

from solvex.heuristic import estimate
from solvex.parser import parse_equation
from solvex.search import solve
from solvex.state import EquationState, Status

x = sympy.Symbol("x")


@pytest.mark.parametrize(
    "state",
    [
        EquationState(x, sympy.Integer(2)),
        EquationState(sympy.Integer(2), x),
        EquationState(sympy.Integer(0), sympy.Integer(5)),
        EquationState(x, x),
    ],
)
def test_estimate_is_zero_for_goal_states(state: EquationState) -> None:
    assert estimate(state) == 0


@pytest.mark.parametrize(
    "text",
    [
        "2*(x+1)=4",
        "x/2=3",
        "2x=x+3",
        "x+2=5",
        "3x=6",
        "2x+3x=10",
    ],
)
def test_unsolved_feature_states_have_positive_estimates(text: str) -> None:
    state = parse_equation(text)

    assert estimate(state) >= 1


def test_estimate_counts_overlapping_features() -> None:
    bracket = sympy.Add(2 * x, 3 * x, 4, evaluate=False)
    lhs = sympy.Mul(sympy.Rational(1, 2), bracket, evaluate=False)
    rhs = sympy.Add(2 * x, 3 * x, 1, evaluate=False)
    state = EquationState(lhs, rhs)

    assert estimate(state) == 6.0


def _generated_equations(seed: int, count: int) -> list[EquationState]:
    """Generate reproducible linear equations with exact rational coefficients."""
    generator = random.Random(seed)
    states = []
    for _ in range(count):
        numerator = generator.choice([-5, -3, -2, 1, 2, 3, 5])
        denominator = generator.choice([1, 1, 2, 3, 4])
        coefficient = sympy.Rational(numerator, denominator)
        left_constant = sympy.Integer(generator.randint(-5, 5))
        right_constant = sympy.Integer(generator.randint(-5, 5))
        states.append(
            EquationState(
                coefficient * x + left_constant,
                right_constant,
            )
        )
    return states


def test_measure_optimality_gap_on_seeded_generated_equations(
    record_property: pytest.RecordProperty,
) -> None:
    overestimates: list[tuple[str, str, float, int]] = []
    checked_states = 0
    equations = _generated_equations(seed=20261231, count=100)

    for initial in equations:
        optimal = solve(initial, strategy="bfs", max_nodes=20000)
        assert not optimal.hit_limit, initial.pretty()
        assert optimal.status is Status.SOLVED, initial.pretty()

        states_on_path = [initial]
        states_on_path.extend(step.after for step in optimal.path)
        for state in states_on_path:
            remaining = solve(state, strategy="bfs", max_nodes=20000)
            assert not remaining.hit_limit, state.pretty()
            if remaining.status is Status.UNSOLVED:
                pytest.fail(f"BFS did not reach a goal from {state.pretty()}")
            checked_states += 1
            heuristic_value = estimate(state)
            optimal_remaining_cost = len(remaining.path)
            if heuristic_value > optimal_remaining_cost:
                overestimates.append(
                    (
                        initial.pretty(),
                        state.pretty(),
                        heuristic_value,
                        optimal_remaining_cost,
                    )
                )

    maximum_gap = max(
        (estimate_value - optimal_cost
         for _, _, estimate_value, optimal_cost in overestimates),
        default=0,
    )
    record_property("seed", 20261231)
    record_property("generated_equations", len(equations))
    record_property("states_checked", checked_states)
    record_property("overestimated_states", len(overestimates))
    record_property("maximum_overestimate", maximum_gap)
    record_property("examples", repr(overestimates[:5]))

    assert checked_states > 0
    assert len(overestimates) == 84
    assert maximum_gap == 1
