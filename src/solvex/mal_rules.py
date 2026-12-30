"""Common incorrect algebra transformations for diagnosing student work."""

from dataclasses import dataclass

import sympy
from sympy.polys.polyerrors import PolynomialError

from solvex.rules import Rule
from solvex.state import EquationState


@dataclass(frozen=True)
class Diagnosis:
    """Identify a common incorrect rule and explain the mistake."""

    rule_name: str
    message: str


def _linear_term_coefficient(
    term: sympy.Expr, var: sympy.Symbol
) -> sympy.Expr | None:
    """Return a term's coefficient when it is a linear variable term."""
    try:
        polynomial = sympy.Poly(term, var)
    except PolynomialError:
        return None
    if polynomial.degree() != 1 or polynomial.nth(0) != 0:
        return None
    return polynomial.nth(1)


def _sign_error_candidates(
    state: EquationState,
) -> list[tuple[EquationState, str]]:
    """Move a misplaced term across equality while retaining its sign."""
    candidates = []
    for term in sympy.Add.make_args(state.lhs):
        if term.has(state.var) or term.is_zero is True:
            continue
        candidates.append(
            (
                EquationState(state.lhs - term, state.rhs + term, state.var),
                f"You moved {term} across the equals sign without changing its sign.",
            )
        )
    for term in sympy.Add.make_args(state.rhs):
        if _linear_term_coefficient(term, state.var) is None:
            continue
        candidates.append(
            (
                EquationState(state.lhs + term, state.rhs - term, state.var),
                f"You moved {term} across the equals sign without changing its sign.",
            )
        )
    return candidates


def _wrong_distribution(expression: sympy.Expr) -> sympy.Expr | None:
    """Apply the error that multiplies only the first term in a bracket."""
    for node in sympy.preorder_traversal(expression):
        if not isinstance(node, sympy.Mul):
            continue
        additive_factor = next(
            (factor for factor in node.args if isinstance(factor, sympy.Add)),
            None,
        )
        if additive_factor is None:
            continue
        terms = sympy.Add.make_args(additive_factor)
        if len(terms) < 2:
            continue
        outside = sympy.Mul(
            *(factor for factor in node.args if factor is not additive_factor)
        )
        malformed_product = outside * terms[0] + sympy.Add(*terms[1:])
        return expression.xreplace({node: malformed_product})
    return None


def _distribution_candidates(
    state: EquationState,
) -> list[tuple[EquationState, str]]:
    """Create wrong expansions on either equation side."""
    candidates = []
    for side_name in ("left", "right"):
        side = getattr(state, "lhs" if side_name == "left" else "rhs")
        malformed = _wrong_distribution(side)
        if malformed is not None:
            if side_name == "left":
                successor = EquationState(malformed, state.rhs, state.var)
            else:
                successor = EquationState(state.lhs, malformed, state.var)
            candidates.append(
                (
                    successor,
                    "When distributing, multiply every term inside the brackets.",
                )
            )

        # Parsing can expand a(b+c) before diagnosis sees the original brackets.
        terms = sympy.Add.make_args(side)
        variable_terms = [
            (term, _linear_term_coefficient(term, state.var))
            for term in terms
            if term.has(state.var)
        ]
        constants = [
            term
            for term in terms
            if not term.has(state.var) and term.is_number is True
        ]
        for variable_term, coefficient in variable_terms:
            if coefficient in (None, 0):
                continue
            for constant in constants:
                malformed_constant = sympy.cancel(constant / coefficient)
                malformed_side = sympy.Add(
                    variable_term,
                    malformed_constant,
                    *(
                        term
                        for term in terms
                        if term not in (variable_term, constant)
                    ),
                )
                if malformed_side == side:
                    continue
                if side_name == "left":
                    successor = EquationState(malformed_side, state.rhs, state.var)
                else:
                    successor = EquationState(state.lhs, malformed_side, state.var)
                candidates.append(
                    (
                        successor,
                        "When distributing, multiply every term inside the brackets.",
                    )
                )
    return candidates


def _one_side_candidates(
    state: EquationState,
) -> list[tuple[EquationState, str]]:
    """Apply additions, subtractions, or divisions to just one side."""
    candidates = []
    for side_name in ("left", "right"):
        side = state.lhs if side_name == "left" else state.rhs
        other_side = state.rhs if side_name == "left" else state.lhs
        for term in sympy.Add.make_args(side):
            if term == 0:
                continue
            for operation, changed_side in (
                ("subtract", side - term),
                ("add", side + term),
            ):
                if changed_side == side:
                    continue
                if side_name == "left":
                    successor = EquationState(changed_side, other_side, state.var)
                else:
                    successor = EquationState(other_side, changed_side, state.var)
                candidates.append(
                    (
                        successor,
                        f"You {operation}ed {term} on only the {side_name} side; "
                        "the same operation must be applied to both sides.",
                    )
                )

    divisors = {
        number
        for side in (state.lhs, state.rhs)
        for number in side.atoms(sympy.Rational)
        if number not in (0, 1, -1)
    }
    for divisor in divisors:
        candidates.extend(
            [
                (
                    EquationState(
                        sympy.cancel(state.lhs / divisor), state.rhs, state.var
                    ),
                    f"You divided only the left side by {divisor}; "
                    "both sides must be divided by the same non-zero number.",
                ),
                (
                    EquationState(
                        state.lhs, sympy.cancel(state.rhs / divisor), state.var
                    ),
                    f"You divided only the right side by {divisor}; "
                    "both sides must be divided by the same non-zero number.",
                ),
            ]
        )
    return candidates


def _unlike_term_candidates(
    state: EquationState,
) -> list[tuple[EquationState, str]]:
    """Incorrectly merge a linear variable term with a constant."""
    candidates = []
    for side_name in ("left", "right"):
        side = state.lhs if side_name == "left" else state.rhs
        terms = sympy.Add.make_args(side)
        variable_terms = [
            (term, _linear_term_coefficient(term, state.var))
            for term in terms
            if term.has(state.var)
        ]
        constants = [
            term
            for term in terms
            if not term.has(state.var) and term.is_number is True
        ]
        for variable_term, coefficient in variable_terms:
            if coefficient is None:
                continue
            for constant in constants:
                incorrectly_combined = (coefficient + constant) * state.var
                remainder = [
                    term
                    for term in terms
                    if term not in (variable_term, constant)
                ]
                wrong_side = sympy.Add(*remainder, incorrectly_combined)
                if side_name == "left":
                    successor = EquationState(wrong_side, state.rhs, state.var)
                else:
                    successor = EquationState(state.lhs, wrong_side, state.var)
                candidates.append(
                    (
                        successor,
                        f"You combined unlike terms {variable_term} and {constant}; "
                        "only terms with the same variable part can be combined.",
                    )
                )
    return candidates


MAL_RULES: list[Rule] = [
    Rule(
        name="sign_error_when_moving_term",
        precondition=lambda state: bool(_sign_error_candidates(state)),
        apply=_sign_error_candidates,
        justification="A term moved across the equality sign must change sign.",
    ),
    Rule(
        name="distribute_to_first_term_only",
        precondition=lambda state: bool(_distribution_candidates(state)),
        apply=_distribution_candidates,
        justification="The outside factor must multiply every term in the bracket.",
    ),
    Rule(
        name="operate_on_one_side_only",
        precondition=lambda state: bool(_one_side_candidates(state)),
        apply=_one_side_candidates,
        justification="The same operation must be applied to both sides.",
    ),
    Rule(
        name="combine_unlike_terms",
        precondition=lambda state: bool(_unlike_term_candidates(state)),
        apply=_unlike_term_candidates,
        justification="Only like terms can be combined.",
    ),
]


def _normalised_difference(state: EquationState) -> sympy.Expr:
    """Move all terms to one side and expand the equation."""
    return sympy.expand(state.lhs - state.rhs)


def _equations_match(first: EquationState, second: EquationState) -> bool:
    """Compare equations after expansion, allowing the whole equation's negation."""
    first_difference = _normalised_difference(first)
    second_difference = _normalised_difference(second)
    return (
        sympy.simplify(first_difference - second_difference) == 0
        or sympy.simplify(first_difference + second_difference) == 0
    )


def diagnose(before: EquationState, student_after: EquationState) -> Diagnosis | None:
    """Return the first malformed-rule diagnosis matching the student's line."""
    for mal_rule in MAL_RULES:
        if not mal_rule.precondition(before):
            continue
        for candidate, message in mal_rule.apply(before):
            if _equations_match(candidate, student_after):
                return Diagnosis(mal_rule.name, message)
    return None
