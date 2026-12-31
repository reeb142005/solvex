"""Tests for progressively revealed, verified hints."""

import pytest

import solvex.hints as hints
from solvex.hints import Hint, HintVerificationError, get_hint
from solvex.parser import parse_equation
from solvex.search import SearchResult
from solvex.state import Status, Step


def test_level_one_hides_rule_name_and_gives_next_move_goal() -> None:
    hint = get_hint(parse_equation("2x+3=11"), level=1)

    assert hint.level == 1
    assert hint.rule_name is None
    assert "constants" in hint.text
    assert "move_term" not in hint.text


@pytest.mark.parametrize("variable", ["x", "y", "z", "a", "t", "m"])
def test_level_one_names_the_real_variable(variable: str) -> None:
    hint = get_hint(parse_equation(f"2{variable}=8"), level=1)

    assert f"Get {variable} by itself." == hint.text


def test_level_two_names_rule_and_justification_without_result() -> None:
    hint = get_hint(parse_equation("2x+3=11"), level=2)

    assert hint.level == 2
    assert hint.rule_name == "move_term"
    assert "move_term" in hint.text
    assert "equation balanced" in hint.text
    assert "2*x = 8" not in hint.text


def test_level_three_shows_the_next_step() -> None:
    hint = get_hint(parse_equation("2x+3=11"), level=3)

    assert hint.level == 3
    assert hint.rule_name == "move_term"
    assert "2*x + 3 = 11 -> 2*x = 8" in hint.text
    assert "Subtract 3 from both sides" in hint.text


def test_level_four_shows_the_complete_verified_solution() -> None:
    state = parse_equation("2x+3=11")
    hint = get_hint(state, level=4)

    assert hint.level == 4
    assert hint.rule_name is not None
    assert "2*x + 3 = 11 -> 2*x = 8" in hint.text
    assert "2*x = 8 -> x = 4" in hint.text
    assert "Solution: x = 4" in hint.text


@pytest.mark.parametrize(
    ("level", "expected_level"),
    [(0, 1), (-4, 1), (5, 4), (20, 4)],
)
def test_hint_level_is_clamped(level: int, expected_level: int) -> None:
    hint = get_hint(parse_equation("2x+3=11"), level=level)

    assert hint.level == expected_level


def test_hint_reports_already_solved_equation() -> None:
    hint = get_hint(parse_equation("x=3"), level=2)

    assert hint.text == "This equation is already solved."
    assert hint.rule_name is None


def test_hint_reports_no_solution() -> None:
    hint = get_hint(parse_equation("2x+1=2x+3"), level=4)

    assert hint.text == "This equation has no solution."
    assert hint.rule_name is None


def test_hint_reports_infinite_solutions() -> None:
    hint = get_hint(parse_equation("2x+1=2x+1"), level=1)

    assert hint.text == "Every real number is a solution."
    assert hint.rule_name is None


def test_quadratic_hint_exposes_discriminant_and_complete_root_set() -> None:
    state = parse_equation("x^2-2=0")

    next_move = get_hint(state, level=1)
    full_solution = get_hint(state, level=4)

    assert "discriminant" in next_move.text
    assert next_move.rule_name is None
    assert "x = {-sqrt(2), sqrt(2)}" in full_solution.text
    assert "quadratic_discriminant" not in full_solution.text


def test_hint_refuses_to_show_unverified_steps(monkeypatch: pytest.MonkeyPatch) -> None:
    original = parse_equation("2x=8")
    wrong_step = Step(
        rule_name="wrong",
        explanation="Incorrect step",
        justification="",
        before=original,
        after=parse_equation("x=3"),
    )
    wrong_result = SearchResult(
        status=Status.SOLVED,
        path=[wrong_step],
        nodes_expanded=1,
        nodes_generated=2,
        max_frontier=1,
        elapsed_ms=0.1,
        strategy="test",
        hit_limit=False,
    )
    monkeypatch.setattr(hints, "solve", lambda state, strategy: wrong_result)

    with pytest.raises(HintVerificationError, match="will not show an unverified hint"):
        get_hint(original, level=4)


def test_hint_type_is_immutable() -> None:
    hint = Hint(level=1, text="Try isolating x.", rule_name=None)

    with pytest.raises(AttributeError):
        hint.level = 2  # type: ignore[misc]
