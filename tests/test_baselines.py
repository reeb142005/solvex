"""Tests for the deterministic fixed-order baseline solver."""

import pytest
import sympy

from evaluation.baselines import _normalize_llm_answer, solve_fixed_order
from solvex.parser import parse_equation
from solvex.search import solve
from solvex.state import EquationState, Status
from solvex.verifier import verify_result


@pytest.mark.parametrize(
    ("text", "expected_status", "expected_solution"),
    [
        ("2x+3=11", Status.SOLVED, sympy.Integer(4)),
        ("3(x-2)=x+4", Status.SOLVED, sympy.Integer(5)),
        ("x/3+1/2=2", Status.SOLVED, sympy.Rational(9, 2)),
        ("2x+1=2x+3", Status.NO_SOLUTION, None),
        ("2x+1=2x+1", Status.INFINITE, None),
    ],
)
def test_solve_fixed_order(
    text: str, expected_status: Status, expected_solution: sympy.Expr | None
) -> None:
    result = solve_fixed_order(parse_equation(text))

    assert result.status is expected_status
    assert result.nodes_expanded == len(result.path)
    assert result.strategy == "fixed_order"
    assert not result.hit_limit
    if expected_solution is not None:
        assert result.path[-1].after == EquationState(
            sympy.Symbol("x"), expected_solution
        )


def test_fixed_order_path_is_longer_than_astar_for_right_side_variable() -> None:
    initial = parse_equation("5=x+2")

    fixed_order = solve_fixed_order(initial)
    a_star = solve(initial, strategy="astar")

    # The fixed priority moves the left constant before swapping sides, costing
    # one extra step compared with swapping first.
    assert fixed_order.status is Status.SOLVED
    assert len(fixed_order.path) > len(a_star.path)


@pytest.mark.parametrize(
    ("text", "expected_status", "expected_roots"),
    [
        ("2x^2+8x+6=0", Status.SOLVED, (-3, -1)),
        ("x^2-2=0", Status.SOLVED, (-sympy.sqrt(2), sympy.sqrt(2))),
        ("x^2+1=0", Status.NO_SOLUTION, ()),
    ],
)
def test_fixed_order_handles_quadratics(
    text: str,
    expected_status: Status,
    expected_roots: tuple[sympy.Expr, ...],
) -> None:
    initial = parse_equation(text)
    result = solve_fixed_order(initial)

    assert result.status is expected_status
    assert not result.hit_limit
    assert verify_result(initial, result).ok
    assert result.path[-1].after.solutions == expected_roots


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("x = {1/2, -3}", "{-3, 1/2}"),
        ("x = 2 or x = -1", "{-1, 2}"),
    ],
)
def test_llm_answer_normalizes_quadratic_root_sets(
    answer: str, expected: str
) -> None:
    assert _normalize_llm_answer(answer) == (expected, "solved")


def test_fixed_order_stops_at_step_limit() -> None:
    result = solve_fixed_order(parse_equation("2x+3=11"), max_steps=1)

    assert result.status is Status.UNSOLVED
    assert result.nodes_expanded == 1
    assert result.hit_limit


def test_fixed_order_does_not_mark_initial_goal_as_limited() -> None:
    result = solve_fixed_order(parse_equation("x=3"), max_steps=0)

    assert result.status is Status.SOLVED
    assert result.nodes_expanded == 0
    assert not result.hit_limit


def test_fixed_order_rejects_negative_step_limit() -> None:
    with pytest.raises(ValueError, match="max_steps"):
        solve_fixed_order(parse_equation("x=3"), max_steps=-1)
