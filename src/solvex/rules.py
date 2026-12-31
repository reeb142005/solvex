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
    try:
        if sympy.Poly(state.lhs - state.rhs, state.var).degree() > 1:
            return []
    except PolynomialError:
        return []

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
        f"Divide both sides by {sympy.sstr(coefficient)} "
        f"to isolate {state.var}."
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


def _quadratic_polynomial(state: EquationState) -> sympy.Poly | None:
    """Return the exact quadratic polynomial when the equation is set to zero."""
    if state.rhs != 0 or state.solutions is not None:
        return None
    try:
        polynomial = sympy.Poly(state.lhs, state.var)
    except PolynomialError:
        return None
    if polynomial.degree() != 2 or any(
        coefficient.is_Rational is not True
        for coefficient in polynomial.all_coeffs()
    ):
        return None
    return polynomial


def _move_all_terms_left_precondition(state: EquationState) -> bool:
    """Check for a quadratic equation with nonzero terms on the right."""
    return state.rhs != 0 and _quadratic_polynomial(
        EquationState(state.lhs - state.rhs, sympy.Integer(0), state.var)
    ) is not None


def _move_all_terms_left_apply(
    state: EquationState,
) -> list[tuple[EquationState, str]]:
    """Move the entire right side of a quadratic equation to the left."""
    if not _move_all_terms_left_precondition(state):
        return []
    return [
        (
            EquationState(sympy.expand(state.lhs - state.rhs), sympy.Integer(0), state.var),
            "Subtract the entire right side from both sides to set the quadratic equal to zero.",
        )
    ]


def _integer_linear_factors(
    expression: sympy.Expr, var: sympy.Symbol
) -> tuple[sympy.Expr, tuple[sympy.Expr, sympy.Expr]] | None:
    """Factor an integer quadratic into two linear factors, including repeats."""
    try:
        polynomial = sympy.Poly(expression, var, domain=sympy.ZZ)
    except (PolynomialError, sympy.polys.polyerrors.CoercionFailed):
        return None
    if polynomial.degree() != 2:
        return None
    unit, factors = polynomial.factor_list()
    linear_factors = []
    for factor, multiplicity in factors:
        if factor.degree() != 1:
            return None
        linear_factors.extend([factor.as_expr()] * multiplicity)
    if len(linear_factors) != 2:
        return None
    return sympy.Integer(unit), (linear_factors[0], linear_factors[1])


def _factor_quadratic_precondition(state: EquationState) -> bool:
    """Check whether the zeroed quadratic factors into integer linear terms."""
    polynomial = _quadratic_polynomial(state)
    return (
        polynomial is not None
        and _product_roots(state) is None
        and _integer_linear_factors(polynomial.as_expr(), state.var) is not None
    )


def _factor_quadratic_apply(
    state: EquationState,
) -> list[tuple[EquationState, str]]:
    """Rewrite a factorable integer quadratic as a product equal to zero."""
    if not _factor_quadratic_precondition(state):
        return []
    polynomial = _quadratic_polynomial(state)
    if polynomial is None:
        return []
    factorization = _integer_linear_factors(polynomial.as_expr(), state.var)
    if factorization is None:
        return []
    unit, factors = factorization
    factored = sympy.Mul(unit, *factors)
    return [
        (
            EquationState(factored, sympy.Integer(0), state.var),
            "Factor the quadratic into two linear factors.",
        )
    ]


def _product_roots(state: EquationState) -> tuple[sympy.Expr, ...] | None:
    """Extract unique exact real roots from two integer linear factors."""
    if state.rhs != 0 or state.solutions is not None:
        return None

    linear_factors = []
    for factor in sympy.Mul.make_args(state.lhs):
        if not factor.has(state.var):
            continue
        if isinstance(factor, sympy.Pow):
            base, exponent = factor.as_base_exp()
            if exponent.is_Integer is not True or exponent < 1:
                return None
            try:
                polynomial = sympy.Poly(base, state.var, domain=sympy.ZZ)
            except (PolynomialError, sympy.polys.polyerrors.CoercionFailed):
                return None
            if polynomial.degree() != 1:
                return None
            linear_factors.extend([base] * int(exponent))
            continue
        try:
            polynomial = sympy.Poly(factor, state.var, domain=sympy.ZZ)
        except (PolynomialError, sympy.polys.polyerrors.CoercionFailed):
            return None
        if polynomial.degree() != 1:
            return None
        linear_factors.append(factor)
    if len(linear_factors) != 2:
        return None
    roots = []
    for factor in linear_factors:
        polynomial = sympy.Poly(factor, state.var)
        root = sympy.cancel(-polynomial.nth(0) / polynomial.nth(1))
        if root.is_real is not True:
            return None
        if not any(sympy.simplify(root - known) == 0 for known in roots):
            roots.append(root)
    roots.sort(key=sympy.default_sort_key)
    return tuple(roots)


def _zero_product_precondition(state: EquationState) -> bool:
    """Check whether a quadratic is a product of two linear factors equal to 0."""
    return _product_roots(state) is not None


def _zero_product_apply(
    state: EquationState,
) -> list[tuple[EquationState, str]]:
    """Record all real roots yielded by the zero-product property."""
    roots = _product_roots(state)
    if roots is None:
        return []
    next_state = EquationState(
        state.lhs,
        state.rhs,
        state.var,
        solutions=roots,
    )
    root_text = ", ".join(sympy.sstr(root) for root in roots)
    if roots:
        explanation = (
            "By the zero-product property, set each factor equal to zero; "
            f"the real roots are {root_text}."
        )
    else:
        explanation = "The zero-product property yields no real roots."
    return [(next_state, explanation)]


def _quadratic_coefficients(
    state: EquationState,
) -> tuple[sympy.Expr, sympy.Expr, sympy.Expr] | None:
    """Return exact rational coefficients a, b, and c for a*x^2+b*x+c=0."""
    polynomial = _quadratic_polynomial(state)
    if polynomial is None:
        return None
    leading, linear, constant = polynomial.all_coeffs()
    return leading, linear, constant


def _quadratic_discriminant(state: EquationState) -> sympy.Expr | None:
    """Calculate the exact quadratic discriminant."""
    coefficients = _quadratic_coefficients(state)
    if coefficients is None:
        return None
    leading, linear, constant = coefficients
    return sympy.cancel(linear**2 - 4 * leading * constant)


def _discriminant_precondition(state: EquationState) -> bool:
    """Check whether a quadratic needs its explicit discriminant calculation."""
    return state.discriminant is None and _quadratic_discriminant(state) is not None


def _discriminant_apply(
    state: EquationState,
) -> list[tuple[EquationState, str]]:
    """Create an explicit intermediate state recording the discriminant sign."""
    discriminant = _quadratic_discriminant(state)
    if discriminant is None or not _discriminant_precondition(state):
        return []
    sign = (
        "positive"
        if discriminant.is_positive
        else "zero"
        if discriminant.is_zero
        else "negative"
    )
    explanation = (
        f"Compute D = b^2 - 4ac = {sympy.sstr(discriminant)}; "
        f"the discriminant is {sign}."
    )
    next_state = EquationState(
        state.lhs,
        state.rhs,
        state.var,
        discriminant=discriminant,
    )
    return [(next_state, explanation)]


def _quadratic_formula_precondition(state: EquationState) -> bool:
    """Check whether the discriminant has been recorded for a quadratic."""
    return (
        state.discriminant is not None
        and _quadratic_coefficients(state) is not None
    )


def _quadratic_formula_apply(
    state: EquationState,
) -> list[tuple[EquationState, str]]:
    """Apply the exact quadratic formula and retain all real roots."""
    if not _quadratic_formula_precondition(state):
        return []
    coefficients = _quadratic_coefficients(state)
    if coefficients is None or state.discriminant is None:
        return []
    leading, linear, _constant = coefficients
    discriminant = state.discriminant
    if discriminant.is_positive:
        radical = sympy.sqrt(discriminant)
        roots = (
            sympy.simplify((-linear - radical) / (2 * leading)),
            sympy.simplify((-linear + radical) / (2 * leading)),
        )
        roots = tuple(sorted(roots, key=sympy.default_sort_key))
        explanation = (
            "Since D is positive, the quadratic formula gives two real "
            f"roots: {', '.join(sympy.sstr(root) for root in roots)}."
        )
    elif discriminant.is_zero:
        root = sympy.simplify(-linear / (2 * leading))
        roots = (root,)
        explanation = (
            f"Since D is zero, the quadratic formula gives the repeated "
            f"real root {sympy.sstr(root)}."
        )
    elif discriminant.is_negative:
        roots = ()
        explanation = "Since D is negative, the quadratic has no real roots."
    else:
        return []

    next_state = EquationState(
        state.lhs,
        state.rhs,
        state.var,
        solutions=roots,
        discriminant=discriminant,
    )
    return [(next_state, explanation)]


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
    Rule(
        name="move_all_terms_left",
        precondition=_move_all_terms_left_precondition,
        apply=_move_all_terms_left_apply,
        justification="Subtracting the same expression from both sides preserves equality.",
    ),
    Rule(
        name="factor_quadratic",
        precondition=_factor_quadratic_precondition,
        apply=_factor_quadratic_apply,
        justification="Factoring rewrites a polynomial as an equal product.",
    ),
    Rule(
        name="zero_product_property",
        precondition=_zero_product_precondition,
        apply=_zero_product_apply,
        justification="A product is zero exactly when at least one factor is zero.",
    ),
    Rule(
        name="quadratic_discriminant",
        precondition=_discriminant_precondition,
        apply=_discriminant_apply,
        justification="The discriminant sign determines the number of real roots.",
    ),
    Rule(
        name="quadratic_formula",
        precondition=_quadratic_formula_precondition,
        apply=_quadratic_formula_apply,
        justification="The quadratic formula gives every root of a quadratic equation.",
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
