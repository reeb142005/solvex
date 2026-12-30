"""Tests for common incorrect transformation rules and diagnosis."""

import pytest
import sympy

from solvex.mal_rules import MAL_RULES, Diagnosis, diagnose
from solvex.parser import parse_equation
from solvex.rules import Rule
from solvex.state import EquationState


@pytest.mark.parametrize(
    ("before", "student_after", "expected_rule", "message_part"),
    [
        (
            "x+3=7",
            "x=7+3",
            "sign_error_when_moving_term",
            "without changing its sign",
        ),
        (
            "2x+3=11",
            "2x=11",
            "operate_on_one_side_only",
            "only the left side",
        ),
        (
            "2x+3=11",
            "5x=11",
            "combine_unlike_terms",
            "unlike terms",
        ),
    ],
)
def test_diagnose_mal_rule(
    before: str,
    student_after: str,
    expected_rule: str,
    message_part: str,
) -> None:
    diagnosis = diagnose(parse_equation(before), parse_equation(student_after))

    assert isinstance(diagnosis, Diagnosis)
    assert diagnosis.rule_name == expected_rule
    assert message_part in diagnosis.message


def test_diagnose_partial_distribution() -> None:
    x = sympy.Symbol("x")
    bracket = sympy.Add(x, 3, evaluate=False)
    before = EquationState(
        sympy.Mul(2, bracket, evaluate=False),
        sympy.Integer(10),
    )
    student_after = parse_equation("2*x+3=10")

    diagnosis = diagnose(before, student_after)

    assert diagnosis is not None
    assert diagnosis.rule_name == "distribute_to_first_term_only"
    assert "every term inside the brackets" in diagnosis.message


@pytest.mark.parametrize(
    ("before", "correct_after"),
    [
        ("x+3=7", "x=7-3"),
        ("2*(x+3)=10", "2*x+6=10"),
        ("2x+3=11", "2x=8"),
        ("2x+3=11", "2x+3=11"),
    ],
)
def test_diagnose_returns_none_for_correct_or_unchanged_steps(
    before: str, correct_after: str
) -> None:
    assert diagnose(parse_equation(before), parse_equation(correct_after)) is None


def test_operate_on_one_side_detects_dividing_only_that_side() -> None:
    diagnosis = diagnose(parse_equation("2x=8"), parse_equation("x=8"))

    assert diagnosis is not None
    assert diagnosis.rule_name == "operate_on_one_side_only"
    assert "divided only the left side" in diagnosis.message


def test_operate_on_one_side_detects_adding_only_one_side() -> None:
    diagnosis = diagnose(parse_equation("2x+3=11"), parse_equation("2x+6=11"))

    assert diagnosis is not None
    assert diagnosis.rule_name == "operate_on_one_side_only"
    assert "added 3 on only the left side" in diagnosis.message


def test_combine_unlike_terms_on_right_side() -> None:
    diagnosis = diagnose(parse_equation("0=2x+3"), parse_equation("0=5x"))

    assert diagnosis is not None
    assert diagnosis.rule_name == "combine_unlike_terms"


def test_normalization_accepts_equation_negation() -> None:
    diagnosis = diagnose(parse_equation("x+3=7"), parse_equation("7+3=x"))

    assert diagnosis is not None
    assert diagnosis.rule_name == "sign_error_when_moving_term"


def test_mal_rules_reuse_rule_structure() -> None:
    assert [rule.name for rule in MAL_RULES] == [
        "sign_error_when_moving_term",
        "distribute_to_first_term_only",
        "operate_on_one_side_only",
        "combine_unlike_terms",
    ]
    assert all(isinstance(rule, Rule) and rule.justification for rule in MAL_RULES)


def test_diagnosis_is_immutable() -> None:
    diagnosis = diagnose(parse_equation("x+3=7"), parse_equation("x=7+3"))

    assert diagnosis is not None
    with pytest.raises(AttributeError):
        diagnosis.message = "changed"  # type: ignore[misc]
