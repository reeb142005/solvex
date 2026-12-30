"""Tests for equation states, transformations, and classification."""

from dataclasses import FrozenInstanceError

import pytest
import sympy

from solvex.state import EquationState, Status, Step, classify


def test_equation_state_pretty_and_as_eq() -> None:
    x = sympy.Symbol("x")
    state = EquationState(2 * x + 3, sympy.Integer(11))

    assert state.pretty() == "2*x + 3 = 11"
    assert state.as_eq() == sympy.Eq(2 * x + 3, 11, evaluate=False)
    assert isinstance(EquationState(x, x).as_eq(), sympy.Equality)


def test_equation_state_equality_and_hash_are_structural() -> None:
    x = sympy.Symbol("x")
    first = EquationState(2 * x, sympy.Integer(11))
    identical = EquationState(2 * x, sympy.Integer(11))
    differently_written = EquationState(
        sympy.Add(x, x, evaluate=False), sympy.Integer(11)
    )

    assert first == identical
    assert hash(first) == hash(identical)
    assert len({first, identical}) == 1
    assert sympy.expand(first.lhs - differently_written.lhs) == 0
    assert first != differently_written


def test_equation_state_default_variable_and_frozen_fields() -> None:
    x = sympy.Symbol("x")
    state = EquationState(x, sympy.Integer(3))
    step = Step("isolate", "Isolate x", "Subtract 1", state, state)

    assert state.var == x
    assert step.rule_name == "isolate"
    with pytest.raises(FrozenInstanceError):
        state.lhs = sympy.Integer(1)  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        step.rule_name = "other"  # type: ignore[misc]


def test_quadratic_solution_sets_are_canonical_and_classified() -> None:
    x = sympy.Symbol("x")
    positive_roots = EquationState(
        x**2 - 2,
        sympy.Integer(0),
        solutions=(sympy.sqrt(2), -sympy.sqrt(2), sympy.sqrt(2)),
    )
    no_roots = EquationState(x**2 + 1, sympy.Integer(0), solutions=())

    assert positive_roots.solutions == (-sympy.sqrt(2), sympy.sqrt(2))
    assert classify(positive_roots) is Status.SOLVED
    assert positive_roots.pretty() == "x = {-sqrt(2), sqrt(2)}"
    assert classify(no_roots) is Status.NO_SOLUTION
    assert no_roots.pretty() == "x has no real solutions"
    assert len({positive_roots, positive_roots}) == 1


def test_quadratic_solution_metadata_rejects_approximate_or_nonreal_roots() -> None:
    x = sympy.Symbol("x")

    with pytest.raises(ValueError, match="exact real"):
        EquationState(x**2 - 2, sympy.Integer(0), solutions=(sympy.Float(1.4),))
    with pytest.raises(ValueError, match="exact real"):
        EquationState(x**2 + 1, sympy.Integer(0), solutions=(sympy.I,))


@pytest.mark.parametrize(
    ("lhs", "rhs", "expected"),
    [
        (sympy.Symbol("x"), sympy.Integer(5), Status.SOLVED),
        (sympy.Integer(5), sympy.Symbol("x"), Status.SOLVED),
        (sympy.Integer(0), sympy.Integer(5), Status.NO_SOLUTION),
        (
            2 * sympy.Symbol("x") + 1,
            2 * sympy.Symbol("x") + 3,
            Status.NO_SOLUTION,
        ),
        (sympy.Integer(3), sympy.Integer(3), Status.INFINITE),
        (2 * sympy.Symbol("x"), 2 * sympy.Symbol("x"), Status.INFINITE),
        (sympy.Symbol("x") + 1, sympy.Integer(4), Status.UNSOLVED),
    ],
)
def test_classify(lhs: sympy.Expr, rhs: sympy.Expr, expected: Status) -> None:
    assert classify(EquationState(lhs, rhs)) is expected
