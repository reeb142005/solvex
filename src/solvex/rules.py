"""Pure algebra transformation rules for linear equation search."""

from collections.abc import Callable
from dataclasses import dataclass
from math import lcm

import sympy
from sympy.polys.polyerrors import PolynomialError

from solvex.state import EquationState


@dataclass(frozen=True)
class Rule:
    """Describe a named equation transformation and its mathematical basis."""

    name: str
    precondition: Callable[[EquationState], bool]
    apply: Callable[[EquationState], list[tuple[EquationState, str]]]
    justification: str


def _has_distributable_product(expression: sympy.Expr) -> bool:
    """Return whether expanding products changes this expression."""
    return sympy.expand_mul(expression) != expression


def _distribute_precondition(state: EquationState) -> bool:
    """Check whether either equation side contains a product over a sum."""
    return _has_distributable_product(state.lhs) or _has_distributable_product(
        state.rhs
    )


def _distribute_apply(state: EquationState) -> list[tuple[EquationState, str]]:
    """Expand one side with a distributive product per successor."""
    if not _distribute_precondition(state):
        return []

    successors = []
    expanded_lhs = sympy.expand_mul(state.lhs)
    if expanded_lhs != state.lhs:
        successors.append(
            (
                EquationState(expanded_lhs, state.rhs, state.var),
                "Distribute multiplication over addition on the left side.",
            )
        )

    expanded_rhs = sympy.expand_mul(state.rhs)
    if expanded_rhs != state.rhs:
        successors.append(
            (
                EquationState(state.lhs, expanded_rhs, state.var),
                "Distribute multiplication over addition on the right side.",
            )
        )
    return successors


def _collect_side(expression: sympy.Expr, var: sympy.Symbol) -> sympy.Expr:
    """Combine like terms without distributing unexpanded products."""
    if _has_distributable_product(expression):
        return expression
    collected = sympy.collect(expression, var)
    if len(sympy.Add.make_args(collected)) < len(sympy.Add.make_args(expression)):
        return collected
    return expression


def _combine_precondition(state: EquationState) -> bool:
    """Check whether collecting changes either side."""
    return (
        _collect_side(state.lhs, state.var) != state.lhs
        or _collect_side(state.rhs, state.var) != state.rhs
    )


def _combine_apply(state: EquationState) -> list[tuple[EquationState, str]]:
    """Collect like terms on each side in one successor."""
    if not _combine_precondition(state):
        return []

    lhs = _collect_side(state.lhs, state.var)
    rhs = _collect_side(state.rhs, state.var)
    changed_sides = []
    if lhs != state.lhs:
        changed_sides.append("left")
    if rhs != state.rhs:
        changed_sides.append("right")
    if len(changed_sides) == 2:
        explanation = "Combine like terms on both sides."
    else:
        explanation = f"Combine like terms on the {changed_sides[0]} side."
    return [(EquationState(lhs, rhs, state.var), explanation)]


def _common_denominator(state: EquationState) -> int:
    """Return the LCM of exact rational denominators in both sides."""
    denominators = [
        int(number.q)
        for expression in (state.lhs, state.rhs)
        for number in expression.atoms(sympy.Rational)
    ]
    return lcm(*denominators)


def _clear_fractions_precondition(state: EquationState) -> bool:
    """Check whether either side contains a non-integer rational."""
    return _common_denominator(state) > 1


def _clear_fractions_apply(state: EquationState) -> list[tuple[EquationState, str]]:
    """Multiply both sides by the common denominator."""
    if not _clear_fractions_precondition(state):
        return []

    factor = _common_denominator(state)
    lhs = sympy.cancel(state.lhs * factor)
    rhs = sympy.cancel(state.rhs * factor)
    explanation = f"Multiply both sides by {factor} to clear the fractions."
    return [(EquationState(lhs, rhs, state.var), explanation)]


def _is_linear_term(term: sympy.Expr, var: sympy.Symbol) -> bool:
    """Return whether a variable-containing term has degree one."""
    try:
        return sympy.Poly(term, var).degree() == 1
    except PolynomialError:
        return False


def _terms_to_move(state: EquationState) -> list[tuple[sympy.Expr, bool]]:
    """Find left constants and right linear variable terms to move."""
    terms = [
        (term, True)
        for term in sympy.Add.make_args(state.lhs)
        if not term.has(state.var) and term.is_zero is not True
    ]
    terms.extend(
        (term, False)
        for term in sympy.Add.make_args(state.rhs)
        if term.has(state.var) and _is_linear_term(term, state.var)
    )
    return terms


def _move_precondition(state: EquationState) -> bool:
    """Check whether a constant or variable term is on the wrong side."""
    return bool(_terms_to_move(state))


def _move_explanation(term: sympy.Expr, direction: str) -> str:
    """Describe the equivalent addition or subtraction used to move a term."""
    if term.could_extract_minus_sign():
        operation = f"Add {sympy.sstr(-term)} to both sides"
    else:
        operation = f"Subtract {sympy.sstr(term)} from both sides"
    return f"{operation} to move it to the {direction}."


def _move_apply(state: EquationState) -> list[tuple[EquationState, str]]:
    """Return one successor for each term that can be moved."""
    terms = _terms_to_move(state)
    if not terms:
        return []

    successors = []
    for term, on_left in terms:
        direction = "right" if on_left else "left"
        next_state = EquationState(state.lhs - term, state.rhs - term, state.var)
        successors.append((next_state, _move_explanation(term, direction)))
    return successors


def _lhs_coefficient(state: EquationState) -> sympy.Expr | None:
    """Return the exact coefficient when the left side is precisely a*x."""
    try:
        polynomial = sympy.Poly(state.lhs, state.var)
    except PolynomialError:
        return None

    if polynomial.degree() != 1 or polynomial.nth(0) != 0:
        return None

    coefficient = polynomial.nth(1)
    if coefficient.is_Rational is not True or coefficient in (0, 1):
        return None
    return coefficient


def _divide_precondition(state: EquationState) -> bool:
    """Check whether the left side is a*x for a rational a other than 0 or 1."""
    return _lhs_coefficient(state) is not None


def _divide_apply(state: EquationState) -> list[tuple[EquationState, str]]:
    """Divide both sides by the non-unit left-side coefficient."""
    coefficient = _lhs_coefficient(state)
    if coefficient is None:
        return []

    lhs = sympy.cancel(state.lhs / coefficient)
    rhs = sympy.cancel(state.rhs / coefficient)
    explanation = (
        f"Divide both sides by {sympy.sstr(coefficient)} to isolate x."
    )
    return [(EquationState(lhs, rhs, state.var), explanation)]


def _swap_precondition(state: EquationState) -> bool:
    """Check whether the variable occurs only on the right side."""
    return not state.lhs.has(state.var) and state.rhs.has(state.var)


def _swap_apply(state: EquationState) -> list[tuple[EquationState, str]]:
    """Swap equation sides when the variable appears only on the right."""
    if not _swap_precondition(state):
        return []
    next_state = EquationState(state.rhs, state.lhs, state.var)
    return [(next_state, "Swap the sides so the variable is on the left.")]


RULES: list[Rule] = [
    Rule(
        name="distribute_brackets",
        precondition=_distribute_precondition,
        apply=_distribute_apply,
        justification=(
            "The distributive property rewrites a(b+c) as ab+ac without "
            "changing the expression."
        ),
    ),
    Rule(
        name="combine_like_terms",
        precondition=_combine_precondition,
        apply=_combine_apply,
        justification="Combining like terms preserves the value of each side.",
    ),
    Rule(
        name="clear_fractions",
        precondition=_clear_fractions_precondition,
        apply=_clear_fractions_apply,
        justification=(
            "Multiplying both sides by the same non-zero number preserves equality."
        ),
    ),
    Rule(
        name="move_term",
        precondition=_move_precondition,
        apply=_move_apply,
        justification=(
            "Adding or subtracting the same term on both sides keeps the "
            "equation balanced."
        ),
    ),
    Rule(
        name="divide_by_coefficient",
        precondition=_divide_precondition,
        apply=_divide_apply,
        justification=(
            "Dividing both sides by the same non-zero coefficient keeps the "
            "equation balanced."
        ),
    ),
    Rule(
        name="swap_sides",
        precondition=_swap_precondition,
        apply=_swap_apply,
        justification="Equality is symmetric: if a=b, then b=a.",
    ),
]


def applicable_successors(
    state: EquationState,
) -> list[tuple[Rule, EquationState, str]]:
    """Return all successors produced by rules whose preconditions hold."""
    successors = []
    for rule in RULES:
        if not rule.precondition(state):
            continue
        successors.extend(
            (rule, next_state, explanation)
            for next_state, explanation in rule.apply(state)
        )
    return successors
