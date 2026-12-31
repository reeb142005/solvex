"""Tests for safe equation parsing and linearity checks."""

import pytest
import sympy

from solvex.parser import (
    ParseError,
    is_linear,
    is_supported_equation,
    parse_equation,
)
from solvex.state import EquationState


@pytest.mark.parametrize(
    ("text", "expected_lhs", "expected_rhs"),
    [
        ("2x+3=11", 2 * sympy.Symbol("x") + 3, sympy.Integer(11)),
        (
            "3(x-2)=x+4",
            3 * (sympy.Symbol("x") - 2),
            sympy.Symbol("x") + 4,
        ),
        ("(x+1)/2 = 3", (sympy.Symbol("x") + 1) / 2, sympy.Integer(3)),
        (
            "x/3 + 1/2 = 2",
            sympy.Symbol("x") / 3 + sympy.Rational(1, 2),
            sympy.Integer(2),
        ),
        ("0.5x = 2", sympy.Symbol("x") / 2, sympy.Integer(2)),
        (
            "  2x + 3 \n = \t11  ",
            2 * sympy.Symbol("x") + 3,
            sympy.Integer(11),
        ),
    ],
)
def test_parse_equation_valid(
    text: str, expected_lhs: sympy.Expr, expected_rhs: sympy.Expr
) -> None:
    state = parse_equation(text)

    assert state == EquationState(expected_lhs, expected_rhs)
    assert not state.lhs.has(sympy.Float)
    assert not state.rhs.has(sympy.Float)


@pytest.mark.parametrize(
    ("text", "variable"),
    [
        ("2y+3=11", "y"),
        ("3(t-2)=t+4", "t"),
        ("a/3+1/2=2", "a"),
        ("z/2=3", "z"),
        ("m+1=4", "m"),
    ],
)
def test_parse_equation_detects_any_lowercase_variable(
    text: str, variable: str
) -> None:
    state = parse_equation(text)

    assert state.var == sympy.Symbol(variable)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "empty"),
        ("2x+3", "missing"),
        ("2x=3=4", "multiple"),
        ("x=y+1", "one variable"),
        ("__import__('os').system('dir')=1", "illegal character"),
        ("1..2=x", "decimal point"),
        ("1/0 = x", "infinity or undefined"),
        ("3=5", "no variable"),
        ("3=3", "no variable"),
        ("X=1", "Uppercase"),
        ("E+1=2", "Uppercase"),
        ("I=1", "Uppercase"),
        ("sin(x)=1", "one variable"),
        ("lambda=1", "one variable"),
        ("!" * 300 + "=1", "illegal character"),
    ],
)
def test_parse_equation_rejects_invalid_input(text: str, message: str) -> None:
    with pytest.raises(ParseError, match=message):
        parse_equation(text)


def test_multiple_variables_report_the_detected_letters() -> None:
    with pytest.raises(ParseError, match="I found x and y"):
        parse_equation("x=y+1")


def test_no_variable_reports_exact_statement_truth() -> None:
    with pytest.raises(ParseError, match="statement is false"):
        parse_equation("3=5")
    with pytest.raises(ParseError, match="statement is true"):
        parse_equation("3=3")


def test_is_linear() -> None:
    assert is_linear(parse_equation("2x+3=11"))
    assert not is_linear(parse_equation("x^2=4"))
    assert not is_linear(parse_equation("1/x=2"))


def test_is_linear_accepts_zero_polynomial() -> None:
    state = EquationState(sympy.Symbol("x"), sympy.Symbol("x"))
    assert is_linear(state)


def test_supported_degree_includes_quadratics_but_not_higher_polynomials() -> None:
    assert is_supported_equation(parse_equation("2x+3=11"))
    assert is_supported_equation(parse_equation("x^2=4"))
    assert not is_supported_equation(parse_equation("x^3=4"))
    assert not is_supported_equation(parse_equation("1/x=2"))
