"""Tests for deterministic calculus derivative parsing and verification."""

import pytest
import sympy

from solvex.calculus import (
    CalculusParseError,
    differentiate,
    parse_derivative_question,
    verify_derivative_step,
)


@pytest.mark.parametrize(
    ("question", "variable", "expression"),
    [
        ("d/dx(x^2)", "x", sympy.Symbol("x") ** 2),
        ("diff(t^2,t)", "t", sympy.Symbol("t") ** 2),
        ("derivative(a^3,a)", "a", sympy.Symbol("a") ** 3),
        (
            "differentiate y^2 + sin(y) with respect to y",
            "y",
            sympy.Symbol("y") ** 2 + sympy.sin(sympy.Symbol("y")),
        ),
        (
            "find derivative of z^2 with respect to z",
            "z",
            sympy.Symbol("z") ** 2,
        ),
        (r"\frac{d}{dx}(x^2)", "x", sympy.Symbol("x") ** 2),
        (r"\frac{d}{d t}(t^2)", "t", sympy.Symbol("t") ** 2),
    ],
)
def test_parse_derivative_question(
    question: str, variable: str, expression: sympy.Expr
) -> None:
    problem = parse_derivative_question(question)

    assert problem.variable == sympy.Symbol(variable)
    assert sympy.simplify(problem.expression - expression) == 0


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("d/dx(x^2)", 2 * sympy.Symbol("x")),
        ("d/dt(t^2+3*t)", 2 * sympy.Symbol("t") + 3),
        ("d/dx(sin(x^2))", 2 * sympy.Symbol("x") * sympy.cos(sympy.Symbol("x") ** 2)),
        ("d/dx(exp(x))", sympy.exp(sympy.Symbol("x"))),
        ("d/dx(log(x))", 1 / sympy.Symbol("x")),
    ],
)
def test_differentiate_returns_verified_common_derivatives(
    question: str, expected: sympy.Expr
) -> None:
    result = differentiate(question)

    assert result.verified
    assert result.steps
    assert sympy.simplify(result.final_expression - expected) == 0
    assert all(
        verify_derivative_step(step, result.problem.variable)
        for step in result.steps
    )


@pytest.mark.parametrize(
    "question",
    [
        "differentiate x^2 with respect to y",
        "d/dx()",
        "diff(x^2)",
        "derivative(x^2,y)",
        "solve x^2=4",
        "d/dx(__import__('os'))",
    ],
)
def test_invalid_derivative_questions_are_friendly(question: str) -> None:
    with pytest.raises(CalculusParseError):
        differentiate(question)
