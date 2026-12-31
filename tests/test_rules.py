"""Tests for explicit algebra transformation rules."""

from dataclasses import FrozenInstanceError

import pytest
import sympy

from solvex.rules import RULES, Rule, applicable_successors
from solvex.state import EquationState

x = sympy.Symbol("x")
RULES_BY_NAME = {rule.name: rule for rule in RULES}


def test_distribute_brackets_on_left_side() -> None:
    bracket = sympy.Add(x, 3, evaluate=False)
    state = EquationState(sympy.Mul(2, bracket, evaluate=False), x)
    rule = RULES_BY_NAME["distribute_brackets"]

    assert rule.precondition(state)
    successors = rule.apply(state)
    assert len(successors) == 1
    assert successors[0][0] == EquationState(2 * x + 6, x)
    assert "left side" in successors[0][1]


def test_distribute_brackets_on_right_side() -> None:
    bracket = sympy.Add(x, 1, evaluate=False)
    state = EquationState(sympy.Integer(5), sympy.Mul(3, bracket, evaluate=False))
    successors = RULES_BY_NAME["distribute_brackets"].apply(state)

    assert len(successors) == 1
    assert successors[0][0] == EquationState(sympy.Integer(5), 3 * x + 3)
    assert "right side" in successors[0][1]


def test_combine_like_terms_on_both_sides() -> None:
    lhs = sympy.Add(2 * x, 3 * x, 4, evaluate=False)
    rhs = sympy.Add(1, 2, evaluate=False)
    rule = RULES_BY_NAME["combine_like_terms"]

    successors = rule.apply(EquationState(lhs, rhs))

    assert len(successors) == 1
    assert successors[0][0] == EquationState(5 * x + 4, sympy.Integer(3))
    assert successors[0][1] == "Combine like terms on both sides."


def test_combine_like_terms_does_not_change_term_order_only() -> None:
    lhs = sympy.Add(x, 2, evaluate=False)
    rhs = sympy.Add(x, 3, evaluate=False)
    rule = RULES_BY_NAME["combine_like_terms"]
    state = EquationState(lhs, rhs)

    assert not rule.precondition(state)
    assert rule.apply(state) == []


def test_combine_like_terms_waits_for_bracket_distribution() -> None:
    bracket = sympy.Add(x, 2, evaluate=False)
    lhs = sympy.Mul(3, bracket, evaluate=False)
    rule = RULES_BY_NAME["combine_like_terms"]
    state = EquationState(lhs, sympy.Integer(5))

    assert not rule.precondition(state)
    assert rule.apply(state) == []


def test_clear_fractions_uses_lcm_from_both_sides() -> None:
    state = EquationState(x / 2 + sympy.Rational(1, 3), sympy.Rational(5, 6))
    rule = RULES_BY_NAME["clear_fractions"]

    successors = rule.apply(state)

    assert len(successors) == 1
    assert successors[0][0] == EquationState(3 * x + 2, sympy.Integer(5))
    assert "by 6" in successors[0][1]


def test_move_term_returns_one_successor_per_misplaced_term() -> None:
    lhs = sympy.Add(x, 2, evaluate=False)
    rhs = sympy.Add(3 * x, 4, evaluate=False)
    rule = RULES_BY_NAME["move_term"]

    successors = rule.apply(EquationState(lhs, rhs))
    states = {next_state for next_state, _ in successors}

    assert len(successors) == 2
    assert states == {
        EquationState(x, 3 * x + 2),
        EquationState(2 - 2 * x, sympy.Integer(4)),
    }
    assert all("both sides" in explanation for _, explanation in successors)


def test_move_negative_terms_adds_their_positive_values() -> None:
    lhs = sympy.Add(x, -3, evaluate=False)
    rhs = sympy.Add(-2 * x, 1, evaluate=False)
    successors = RULES_BY_NAME["move_term"].apply(EquationState(lhs, rhs))

    assert {explanation for _, explanation in successors} == {
        "Add 3 to both sides to move it to the right.",
        "Add 2*x to both sides to move it to the left.",
    }


def test_move_term_does_not_move_non_linear_variable_terms() -> None:
    state = EquationState(x, 1 / x)
    rule = RULES_BY_NAME["move_term"]

    assert not rule.precondition(state)
    assert rule.apply(state) == []
    quadratic = EquationState(x**2 + 3, sympy.Integer(5))
    assert not rule.precondition(quadratic)
    assert rule.apply(quadratic) == []


@pytest.mark.parametrize("variable", ["x", "y", "z", "a", "t", "m"])
def test_divide_by_coefficient(variable: str) -> None:
    rule = RULES_BY_NAME["divide_by_coefficient"]
    var = sympy.Symbol(variable)
    successors = rule.apply(EquationState(3 * var, sympy.Integer(12), var))

    assert len(successors) == 1
    assert successors[0][0] == EquationState(var, sympy.Integer(4), var)
    assert "Divide both sides by 3" in successors[0][1]
    assert f"isolate {variable}" in successors[0][1]


def test_divide_by_rational_coefficient() -> None:
    rule = RULES_BY_NAME["divide_by_coefficient"]
    successors = rule.apply(EquationState(x / 2, sympy.Integer(3)))

    assert len(successors) == 1
    assert successors[0][0] == EquationState(x, sympy.Integer(6))


def test_divide_by_coefficient_does_not_apply_to_non_polynomial_lhs() -> None:
    rule = RULES_BY_NAME["divide_by_coefficient"]
    state = EquationState(1 / x, sympy.Integer(3))

    assert not rule.precondition(state)
    assert rule.apply(state) == []


def test_divide_by_zero_coefficient_does_not_apply() -> None:
    rule = RULES_BY_NAME["divide_by_coefficient"]
    state = EquationState(sympy.Integer(0), sympy.Integer(3))

    assert not rule.precondition(state)
    assert rule.apply(state) == []


def test_swap_sides_when_variable_is_only_on_right() -> None:
    rule = RULES_BY_NAME["swap_sides"]
    successors = rule.apply(EquationState(sympy.Integer(5), x + 2))

    assert len(successors) == 1
    assert successors[0][0] == EquationState(x + 2, sympy.Integer(5))
    assert "variable is on the left" in successors[0][1]


def test_move_all_terms_left_sets_quadratic_equal_to_zero() -> None:
    rule = RULES_BY_NAME["move_all_terms_left"]

    successors = rule.apply(EquationState(x**2, sympy.Integer(4)))

    assert len(successors) == 1
    assert successors[0][0] == EquationState(x**2 - 4, sympy.Integer(0))
    assert "right side" in successors[0][1]
    assert rule.apply(EquationState(x**2, sympy.Integer(0))) == []


def test_factor_quadratic_factors_only_integer_factorable_polynomials() -> None:
    rule = RULES_BY_NAME["factor_quadratic"]
    factorable = EquationState(x**2 - 5 * x + 6, sympy.Integer(0))
    not_factorable = EquationState(x**2 - 2, sympy.Integer(0))

    successors = rule.apply(factorable)

    assert len(successors) == 1
    factored = successors[0][0]
    assert sympy.expand(factored.lhs) == x**2 - 5 * x + 6
    assert len(sympy.Mul.make_args(factored.lhs)) == 2
    assert rule.apply(factored) == []
    assert not rule.precondition(not_factorable)
    assert rule.apply(not_factorable) == []


def test_zero_product_property_requires_explicit_linear_factors() -> None:
    rule = RULES_BY_NAME["zero_product_property"]
    factored = EquationState((x - 2) * (x + 1), sympy.Integer(0))
    expanded = EquationState(x**2 - x - 2, sympy.Integer(0))

    successors = rule.apply(factored)

    assert len(successors) == 1
    assert successors[0][0].solutions == (-1, 2)
    assert "real roots are -1, 2" in successors[0][1]
    assert not rule.precondition(expanded)
    assert rule.apply(expanded) == []


@pytest.mark.parametrize(
    ("text", "expected_discriminant", "expected_sign", "expected_roots"),
    [
        ("x^2-2=0", 8, "positive", (-sympy.sqrt(2), sympy.sqrt(2))),
        ("x^2-2x+1=0", 0, "zero", (sympy.Integer(1),)),
        ("x^2+1=0", -4, "negative", ()),
    ],
)
def test_discriminant_and_quadratic_formula_cover_all_signs(
    text: str,
    expected_discriminant: int,
    expected_sign: str,
    expected_roots: tuple[sympy.Expr, ...],
) -> None:
    from solvex.parser import parse_equation

    state = parse_equation(text)
    discriminant_rule = RULES_BY_NAME["quadratic_discriminant"]
    formula_rule = RULES_BY_NAME["quadratic_formula"]

    discriminant_state = discriminant_rule.apply(state)[0][0]
    formula_state, formula_explanation = formula_rule.apply(discriminant_state)[0]

    assert discriminant_state.discriminant == expected_discriminant
    assert expected_sign in discriminant_state.pretty()
    assert formula_state.solutions == expected_roots
    assert expected_sign in formula_explanation
    assert formula_rule.apply(state) == []


@pytest.mark.parametrize("rule", RULES, ids=lambda rule: rule.name)
def test_rules_return_no_successors_when_preconditions_fail(rule: Rule) -> None:
    state = EquationState(x, sympy.Integer(2))

    assert not rule.precondition(state)
    assert rule.apply(state) == []


def test_applicable_successors_tags_each_result_with_its_rule() -> None:
    lhs = sympy.Add(x, 2, evaluate=False)
    rhs = sympy.Add(3 * x, 4, evaluate=False)

    successors = applicable_successors(EquationState(lhs, rhs))

    assert len(successors) == 2
    assert all(rule.name == "move_term" for rule, _, _ in successors)
    assert applicable_successors(EquationState(x, sympy.Integer(2))) == []


def test_rules_are_frozen_dataclasses_with_justifications() -> None:
    assert [rule.name for rule in RULES] == [
        "distribute_brackets",
        "combine_like_terms",
        "clear_fractions",
        "move_term",
        "divide_by_coefficient",
        "swap_sides",
        "move_all_terms_left",
        "factor_quadratic",
        "zero_product_property",
        "quadratic_discriminant",
        "quadratic_formula",
    ]
    assert all(isinstance(rule, Rule) and rule.justification for rule in RULES)
    with pytest.raises(FrozenInstanceError):
        RULES[0].name = "changed"  # type: ignore[misc]
