"""Tests for independent transformation and result verification."""

import pytest
import sympy

from solvex.parser import parse_equation
from solvex.search import SearchResult, solve
from solvex.state import EquationState, Status, Step
from solvex.verifier import (
    StepCheck,
    VerificationReport,
    check_solution,
    check_step,
    verify_result,
)

x = sympy.Symbol("x")


def test_check_step_accepts_equivalent_transformations() -> None:
    valid_steps = [
        (parse_equation("2x+3=11"), parse_equation("2x=8")),
        (parse_equation("3(x-2)=x+4"), parse_equation("3x-6=x+4")),
        (parse_equation("x/2=3"), parse_equation("x=6")),
        (parse_equation("5=x"), parse_equation("x=5")),
    ]

    for before, after in valid_steps:
        check = check_step(before, after)
        assert check.ok
        assert "fine" in check.reason


def test_check_step_reports_lost_and_added_solutions() -> None:
    cases = [
        (parse_equation("2x=8"), parse_equation("x=3")),
        (parse_equation("2x+3=11"), parse_equation("2x=14")),
        (parse_equation("x/2=3"), parse_equation("x=3/2")),
    ]

    for before, after in cases:
        check = check_step(before, after)
        assert not check.ok
        assert "lost solutions" in check.reason
        assert "added solutions" in check.reason


def test_check_step_flags_division_by_variable() -> None:
    before = EquationState(x**2, x)
    after = EquationState(x, sympy.Integer(1))

    check = check_step(before, after)

    assert not check.ok
    assert "lost solutions" in check.reason
    assert "expression containing the variable" in check.reason


def test_check_solution_uses_exact_substitution() -> None:
    original = parse_equation("3x=1")

    assert check_solution(original, sympy.Rational(1, 3))
    assert not check_solution(original, sympy.Rational(1, 2))
    assert not check_solution(original, 0.3333333333333333)


@pytest.mark.parametrize("variable", ["x", "y", "z", "a", "t", "m"])
def test_check_step_and_solution_work_for_any_letter(variable: str) -> None:
    original = parse_equation(f"2{variable}+3=11")
    after = parse_equation(f"2{variable}=8")

    assert check_step(original, after).ok
    assert check_solution(original, sympy.Integer(4))


def test_verify_result_accepts_correct_solved_result() -> None:
    original = parse_equation("2x+3=11")
    result = solve(original, strategy="bfs")

    report = verify_result(original, result)

    assert isinstance(report, VerificationReport)
    assert report.ok
    assert report.final_ok
    assert all(step_check.ok for step_check in report.per_step)
    assert not report.messages


def test_verify_result_rejects_wrong_step_and_answer() -> None:
    original = parse_equation("2x=8")
    wrong_step = Step(
        rule_name="incorrect",
        explanation="Incorrectly claim x is 3.",
        justification="",
        before=original,
        after=parse_equation("x=3"),
    )
    result = SearchResult(
        status=Status.SOLVED,
        path=[wrong_step],
        nodes_expanded=1,
        nodes_generated=2,
        max_frontier=1,
        elapsed_ms=0.0,
        strategy="test",
        hit_limit=False,
    )

    report = verify_result(original, result)

    assert not report.ok
    assert not report.per_step[0].ok
    assert not report.final_ok


def test_verify_result_confirms_no_solution_and_infinite_statuses() -> None:
    no_solution = parse_equation("2x+1=2x+3")
    infinite = parse_equation("2x+1=2x+1")

    no_solution_report = verify_result(no_solution, solve(no_solution, strategy="bfs"))
    infinite_report = verify_result(infinite, solve(infinite, strategy="bfs"))

    assert no_solution_report.ok
    assert no_solution_report.final_ok
    assert infinite_report.ok
    assert infinite_report.final_ok


@pytest.mark.parametrize(
    ("text", "expected_status", "expected_roots"),
    [
        ("x^2-2=0", Status.SOLVED, (-sympy.sqrt(2), sympy.sqrt(2))),
        ("x^2-2x+1=0", Status.SOLVED, (sympy.Integer(1),)),
        ("x^2+1=0", Status.NO_SOLUTION, ()),
    ],
)
def test_verify_result_checks_the_complete_quadratic_root_set(
    text: str,
    expected_status: Status,
    expected_roots: tuple[sympy.Expr, ...],
) -> None:
    original = parse_equation(text)
    result = solve(original)

    assert result.status is expected_status
    assert result.path[-1].after.solutions == expected_roots
    assert verify_result(original, result).ok


def test_verifier_rejects_a_quadratic_result_that_loses_a_root() -> None:
    original = parse_equation("x^2-2=0")
    incomplete = EquationState(
        original.lhs,
        original.rhs,
        original.var,
        solutions=(sympy.sqrt(2),),
    )
    wrong_step = Step(
        rule_name="wrong_quadratic_formula",
        explanation="Only one root is reported.",
        justification="",
        before=original,
        after=incomplete,
    )
    result = SearchResult(
        status=Status.SOLVED,
        path=[wrong_step],
        nodes_expanded=1,
        nodes_generated=2,
        max_frontier=1,
        elapsed_ms=0.1,
        strategy="test",
        hit_limit=False,
    )

    report = verify_result(original, result)

    assert not report.ok
    assert not report.per_step[0].ok
    assert "lost solutions" in report.per_step[0].reason
    assert not report.final_ok


def test_verify_result_rejects_unsolved_result() -> None:
    original = parse_equation("2x+3=11")
    result = solve(original, max_nodes=0)

    report = verify_result(original, result)

    assert not report.ok
    assert not report.final_ok
    assert any("UNSOLVED" in message for message in report.messages)


def test_step_check_is_immutable() -> None:
    check = check_step(parse_equation("x=1"), parse_equation("1=x"))

    assert isinstance(check, StepCheck)
    with pytest.raises(AttributeError):
        check.ok = False  # type: ignore[misc]
