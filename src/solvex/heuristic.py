"""Heuristic estimates for remaining algebra transformation steps."""

import sympy
from sympy.polys.polyerrors import PolynomialError

from solvex.state import EquationState, Status, classify


def _has_brackets_to_expand(state: EquationState) -> bool:
    """Return whether expansion changes either side."""
    return any(sympy.expand(side) != side for side in (state.lhs, state.rhs))


def _has_fractions(state: EquationState) -> bool:
    """Return whether either side contains a rational with denominator > 1."""
    return any(
        number.q != 1
        for side in (state.lhs, state.rhs)
        for number in side.atoms(sympy.Rational)
    )


def _has_variable_on_rhs(state: EquationState) -> bool:
    """Return whether a term involving the variable is on the right."""
    expanded_rhs = sympy.expand(state.rhs)
    return any(term.has(state.var) for term in sympy.Add.make_args(expanded_rhs))


def _has_constant_next_to_variable_on_lhs(state: EquationState) -> bool:
    """Return whether the expanded left side has both variable and constant terms."""
    terms = sympy.Add.make_args(sympy.expand(state.lhs))
    has_variable = any(term.has(state.var) for term in terms)
    has_constant = any(not term.has(state.var) for term in terms)
    return has_variable and has_constant


def _lhs_variable_coefficient_is_not_one(state: EquationState) -> bool:
    """Return whether the linear coefficient on the left differs from one."""
    try:
        polynomial = sympy.Poly(sympy.expand(state.lhs), state.var)
    except PolynomialError:
        return False
    if polynomial.degree() < 1:
        return False
    coefficient = polynomial.coeff_monomial(state.var)
    return coefficient != 1


def _has_like_terms_to_combine(state: EquationState) -> bool:
    """Return whether collecting terms reduces either side's additive term count."""
    for side in (state.lhs, state.rhs):
        expanded_side = sympy.expand(side)
        collected = sympy.collect(expanded_side, state.var)
        if len(sympy.Add.make_args(collected)) < len(
            sympy.Add.make_args(expanded_side)
        ):
            return True
    return False


def estimate(state: EquationState) -> float:
    """Estimate remaining rules by counting present algebraic features.

    A terminal state needs no more applications. Each counted feature normally
    requires a rule: bracket products need distribution, rational denominators
    need clearing, right-side variable terms and left-side constants need
    moving, a non-unit left coefficient needs division, and repeated like terms
    need combining. These features can overlap in one rule application, so this
    estimate is not guaranteed to be admissible.
    """
    if classify(state) is not Status.UNSOLVED:
        return 0.0

    features = (
        _has_brackets_to_expand(state),
        _has_fractions(state),
        _has_variable_on_rhs(state),
        _has_constant_next_to_variable_on_lhs(state),
        _lhs_variable_coefficient_is_not_one(state),
        _has_like_terms_to_combine(state),
    )
    return float(sum(features))
