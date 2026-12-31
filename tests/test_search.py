"""Tests for BFS, A*, and greedy equation search."""

import pytest
import sympy

import solvex.heuristic as heuristic
import solvex.search as search
from solvex.parser import parse_equation
from solvex.rules import RULES
from solvex.search import SearchResult, solve
from solvex.state import EquationState, Status
from solvex.verifier import verify_result


@pytest.mark.parametrize("strategy", ["bfs", "astar"])
@pytest.mark.parametrize(
    ("text", "expected_value"),
    [
        ("2x+3=11", sympy.Integer(4)),
        ("3(x-2)=x+4", sympy.Integer(5)),
        ("x/3+1/2=2", sympy.Rational(9, 2)),
    ],
)
def test_search_solves_linear_equations(
    strategy: str, text: str, expected_value: sympy.Expr
) -> None:
    initial = parse_equation(text)
    result = solve(initial, strategy=strategy)  # type: ignore[arg-type]

    assert result.status is Status.SOLVED
    assert result.path
    assert result.path[-1].after == EquationState(initial.var, expected_value)
    assert all(
        step.after == next_step.before
        for step, next_step in zip(result.path, result.path[1:])
    )


@pytest.mark.parametrize("strategy", ["bfs", "astar"])
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2x+1=2x+3", Status.NO_SOLUTION),
        ("2x+1=2x+1", Status.INFINITE),
    ],
)
def test_search_classifies_variable_free_equations(
    strategy: str, text: str, expected: Status
) -> None:
    result = solve(parse_equation(text), strategy=strategy)  # type: ignore[arg-type]

    assert result.status is expected
    assert not result.hit_limit


@pytest.mark.parametrize(
    ("text", "expected_status", "expected_roots"),
    [
        ("x^2-5x+6=0", Status.SOLVED, (sympy.Integer(2), sympy.Integer(3))),
        ("x^2-2x+1=0", Status.SOLVED, (sympy.Integer(1),)),
        (
            "x^2-2=0",
            Status.SOLVED,
            (-sympy.sqrt(2), sympy.sqrt(2)),
        ),
        ("x^2+1=0", Status.NO_SOLUTION, ()),
        ("x^2=4", Status.SOLVED, (-sympy.Integer(2), sympy.Integer(2))),
    ],
)
def test_search_solves_or_classifies_quadratics(
    text: str,
    expected_status: Status,
    expected_roots: tuple[sympy.Expr, ...],
) -> None:
    initial = parse_equation(text)
    result = solve(initial, strategy="astar")

    assert result.status is expected_status
    assert result.path
    assert result.path[-1].after.solutions == expected_roots
    assert verify_result(initial, result).ok


@pytest.mark.parametrize(
    "text",
    [
        "2x+3=11",
        "3(x-2)=x+4",
        "x/3+1/2=2",
        "2x+1=2x+3",
        "2x+1=2x+1",
    ],
)
def test_zero_heuristic_astar_matches_bfs_path_length(
    text: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(heuristic, "estimate", lambda _state: 0)
    initial = parse_equation(text)

    breadth_first = solve(initial, strategy="bfs")
    a_star = solve(initial, strategy="astar")

    assert a_star.status is breadth_first.status
    assert len(a_star.path) == len(breadth_first.path)


def test_greedy_search_uses_the_supported_strategy() -> None:
    result = solve(parse_equation("2x+3=11"), strategy="greedy")

    assert result.status is Status.SOLVED
    assert result.strategy == "greedy"


@pytest.mark.parametrize("variable", ["x", "y", "z", "a", "t", "m"])
@pytest.mark.parametrize("strategy", ["bfs", "astar"])
def test_search_solves_any_single_letter_variable(
    variable: str, strategy: str
) -> None:
    initial = parse_equation(f"2{variable}+3=11")
    result = solve(initial, strategy=strategy)  # type: ignore[arg-type]

    assert result.status is Status.SOLVED
    assert result.path[-1].after == EquationState(
        sympy.Symbol(variable), sympy.Integer(4), sympy.Symbol(variable)
    )


@pytest.mark.parametrize(
    ("equation", "variable"),
    [
        ("2x+3=11", "y"),
        ("3(x-2)=x+4", "z"),
        ("x/3+1/2=2", "a"),
        ("2x+5=x+9", "t"),
        ("(x+1)/3=2", "m"),
        ("5-2(x-1)=x+1", "y"),
        ("2x=8", "z"),
        ("x/2=3", "a"),
        ("5=x+2", "t"),
        ("3x-6=x+4", "m"),
    ],
)
def test_renaming_x_preserves_search_and_numeric_solution(
    equation: str, variable: str
) -> None:
    x_result = solve(parse_equation(equation), strategy="astar")
    renamed = equation.replace("x", variable)
    renamed_result = solve(parse_equation(renamed), strategy="astar")

    assert len(x_result.path) == len(renamed_result.path)
    assert [step.rule_name for step in x_result.path] == [
        step.rule_name for step in renamed_result.path
    ]
    assert x_result.nodes_expanded == renamed_result.nodes_expanded
    x_final = x_result.path[-1].after if x_result.path else parse_equation(equation)
    renamed_final = (
        renamed_result.path[-1].after
        if renamed_result.path
        else parse_equation(renamed)
    )
    x_value = x_final.rhs if x_final.lhs == x_final.var else x_final.lhs
    renamed_value = (
        renamed_final.rhs
        if renamed_final.lhs == renamed_final.var
        else renamed_final.lhs
    )
    assert sympy.simplify(x_value - renamed_value) == 0


def test_default_heuristic_is_positive_for_unsolved_equation() -> None:
    assert heuristic.estimate(parse_equation("2x+3=11")) >= 1


def test_search_limit_returns_unsolved_result() -> None:
    result = solve(parse_equation("2x+3=11"), max_nodes=0)

    assert result.status is Status.UNSOLVED
    assert result.hit_limit
    assert result.nodes_expanded == 0
    assert result.nodes_generated == 1


def test_search_rejects_unknown_strategies_and_negative_limits() -> None:
    initial = parse_equation("2x+3=11")

    with pytest.raises(ValueError, match="strategy"):
        solve(initial, strategy="depth-first")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="max_nodes"):
        solve(initial, max_nodes=-1)


def test_astar_reopens_cheaper_state_and_waits_until_goal_is_popped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    x = sympy.Symbol("x")
    start = EquationState(x + 1, sympy.Integer(10))
    branch = EquationState(x + 2, sympy.Integer(10))
    delayed = EquationState(x + 3, sympy.Integer(10))
    middle = EquationState(x + 4, sympy.Integer(10))
    merge = EquationState(x + 5, sympy.Integer(10))
    goal = EquationState(x, sympy.Integer(2))
    edge_rule = RULES[0]
    edges = {
        start: [
            (edge_rule, branch, "start to branch"),
            (edge_rule, delayed, "start to delayed"),
        ],
        branch: [(edge_rule, middle, "branch to middle")],
        middle: [(edge_rule, merge, "middle to merge")],
        merge: [(edge_rule, goal, "merge to goal")],
        delayed: [(edge_rule, merge, "delayed to merge")],
    }
    estimates = {
        start: 0,
        branch: 0,
        delayed: 100,
        middle: 0,
        merge: 0,
        goal: 100,
    }

    monkeypatch.setattr(
        search.rules,
        "applicable_successors",
        lambda state: edges.get(state, []),
    )
    monkeypatch.setattr(heuristic, "estimate", lambda state: estimates[state])

    result = solve(start, strategy="astar")

    assert result.status is Status.SOLVED
    assert len(result.path) == 3
    assert [step.after for step in result.path] == [delayed, merge, goal]


def test_search_result_is_frozen() -> None:
    result = solve(parse_equation("2x+3=11"), strategy="bfs")

    assert isinstance(result, SearchResult)
    with pytest.raises(AttributeError):
        result.status = Status.UNSOLVED  # type: ignore[misc]
