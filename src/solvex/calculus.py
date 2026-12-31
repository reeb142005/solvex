"""Deterministic calculus derivative parsing, rules, and verification."""

from __future__ import annotations

from dataclasses import dataclass
from string import ascii_lowercase
from typing import Callable

import sympy
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    rationalize,
    standard_transformations,
)

_TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
    rationalize,
)
_GLOBALS = {
    "__builtins__": {},
    "Integer": sympy.Integer,
    "Rational": sympy.Rational,
    "Symbol": sympy.Symbol,
}
_LOCAL_SYMBOLS = {
    letter: sympy.Symbol(letter) for letter in ascii_lowercase
}
_LOCAL_SYMBOLS.update(
    {
        "sin": sympy.sin,
        "cos": sympy.cos,
        "tan": sympy.tan,
        "asin": sympy.asin,
        "acos": sympy.acos,
        "atan": sympy.atan,
        "sinh": sympy.sinh,
        "cosh": sympy.cosh,
        "tanh": sympy.tanh,
        "exp": sympy.exp,
        "log": sympy.log,
        "ln": sympy.log,
        "sqrt": sympy.sqrt,
        "Abs": sympy.Abs,
        "pi": sympy.pi,
    }
)


class CalculusParseError(ValueError):
    """Report a derivative question that cannot be parsed safely."""


@dataclass(frozen=True)
class DerivativeProblem:
    """Contain a parsed expression and differentiation variable."""

    question: str
    expression: sympy.Expr
    variable: sympy.Symbol


@dataclass(frozen=True)
class DerivativeStep:
    """Describe one verified derivative rule application."""

    rule_name: str
    explanation: str
    justification: str
    before: sympy.Expr
    after: sympy.Expr


@dataclass(frozen=True)
class DerivativeResult:
    """Contain verified derivative steps and the final derivative."""

    problem: DerivativeProblem
    steps: list[DerivativeStep]
    final_expression: sympy.Expr
    verified: bool


def _normalize_latex(text: str) -> str:
    """Normalize common derivative LaTeX into text-question syntax."""
    replacements = {
        r"\frac{d}{dx}": "d/dx",
        r"\frac{d}{d": "d/d",
        r"\mathrm{d}": "d",
        r"\left": "",
        r"\right": "",
        r"\cdot": "*",
        r"\times": "*",
        r"\sin": "sin",
        r"\cos": "cos",
        r"\tan": "tan",
        r"\exp": "exp",
        r"\log": "log",
        r"\ln": "ln",
        r"\sqrt": "sqrt",
        r"\pi": "pi",
        "$": "",
    }
    normalized = text.strip()
    for source, target in replacements.items():
        normalized = normalized.replace(source, target)
    normalized = normalized.replace("{", "(").replace("}", ")")
    normalized = normalized.replace("d/d ", "d/d")
    for letter in ascii_lowercase:
        normalized = normalized.replace(f"d/d{letter})(", f"d/d{letter}(")
    normalized = normalized.replace("  ", " ").strip()
    return normalized


def _parse_expression(text: str) -> sympy.Expr:
    """Parse a restricted expression with lowercase symbols and common functions."""
    normalized = " ".join(text.split())
    if not normalized:
        raise CalculusParseError("The derivative expression is empty.")
    allowed = set("0123456789abcdefghijklmnopqrstuvwxyz+-*/^().= ")
    if any(character not in allowed for character in normalized):
        raise CalculusParseError(
            "The expression contains an unsupported character."
        )
    if any(character.isupper() for character in normalized):
        raise CalculusParseError(
            "Uppercase letters are not supported in derivative expressions."
        )
    try:
        expression = parse_expr(
            normalized,
            local_dict=_LOCAL_SYMBOLS,
            global_dict=_GLOBALS,
            transformations=_TRANSFORMATIONS,
        )
    except Exception as error:
        raise CalculusParseError(
            "The derivative expression could not be parsed."
        ) from error
    if expression.has(sympy.zoo, sympy.nan, sympy.oo):
        raise CalculusParseError(
            "The derivative expression contains an undefined value."
        )
    return expression


def parse_derivative_question(question: str) -> DerivativeProblem:
    """Parse common derivative text and LaTeX forms."""
    normalized = _normalize_latex(question)
    lowered = normalized.lower()
    variable = sympy.Symbol("x")
    expression_text = ""

    if lowered.startswith("d/d"):
        variable_text = normalized[3:4]
        if variable_text not in ascii_lowercase:
            raise CalculusParseError("The derivative variable must be a lowercase letter.")
        variable = sympy.Symbol(variable_text)
        remainder = normalized[4:].strip()
        if remainder.startswith("(") and remainder.endswith(")"):
            remainder = remainder[1:-1]
        expression_text = remainder
    elif lowered.startswith("diff("):
        inner = normalized[5:-1] if normalized.endswith(")") else ""
        parts = inner.rsplit(",", maxsplit=1)
        if len(parts) != 2:
            raise CalculusParseError("Use diff(expression, variable).")
        expression_text, variable_text = parts
        if variable_text.strip() not in ascii_lowercase:
            raise CalculusParseError("The derivative variable must be a lowercase letter.")
        variable = sympy.Symbol(variable_text.strip())
    elif lowered.startswith("derivative("):
        inner = normalized[11:-1] if normalized.endswith(")") else ""
        parts = inner.rsplit(",", maxsplit=1)
        if len(parts) != 2:
            raise CalculusParseError("Use derivative(expression, variable).")
        expression_text, variable_text = parts
        if variable_text.strip() not in ascii_lowercase:
            raise CalculusParseError("The derivative variable must be a lowercase letter.")
        variable = sympy.Symbol(variable_text.strip())
    elif "differentiate" in lowered or "find derivative of" in lowered:
        marker = "differentiate"
        if marker in lowered:
            expression_text = normalized[lowered.index(marker) + len(marker):].strip()
        else:
            expression_text = normalized[
                lowered.index("find derivative of") + len("find derivative of"):
            ].strip()
        for phrase in (" with respect to ", " wrt "):
            if phrase in expression_text.lower():
                left, right = expression_text.lower().split(phrase, maxsplit=1)
                expression_text = expression_text[: len(left)].strip()
                variable_text = right.strip()[:1]
                if variable_text not in ascii_lowercase:
                    raise CalculusParseError(
                        "The derivative variable must be a lowercase letter."
                    )
                variable = sympy.Symbol(variable_text)
                break
    else:
        raise CalculusParseError(
            "Use d/dx(expression), diff(expression, x), or "
            "differentiate expression with respect to x."
        )

    expression = _parse_expression(expression_text)
    if variable not in expression.free_symbols and expression != variable:
        raise CalculusParseError(
            f"The expression does not contain the variable {variable}."
        )
    return DerivativeProblem(normalized, expression, variable)


def _derivative_target(expression: sympy.Expr, variable: sympy.Symbol) -> sympy.Expr:
    """Return the exact derivative target for a rule step."""
    return sympy.diff(expression, variable)


def _product_rule(
    expression: sympy.Mul, variable: sympy.Symbol
) -> sympy.Expr:
    """Build a product-rule target for one or more factors."""
    factors = list(expression.args)
    if len(factors) == 1:
        return sympy.diff(factors[0], variable)
    target = sympy.Integer(0)
    for index, factor in enumerate(factors):
        term = sympy.Derivative(factor, variable, evaluate=False)
        for other_index, other in enumerate(factors):
            if other_index != index:
                term *= other
        target += term
    return target


def _power_rule(
    expression: sympy.Pow, variable: sympy.Symbol
) -> sympy.Expr:
    """Build a power/chain-rule target."""
    base, exponent = expression.as_base_exp()
    if exponent.is_number:
        return exponent * base ** (exponent - 1) * sympy.Derivative(
            base, variable, evaluate=False
        )
    return sympy.diff(expression, variable)


def _rule_target(
    expression: sympy.Expr, variable: sympy.Symbol
) -> tuple[str, sympy.Expr]:
    """Return the rule name and target for one expression."""
    if expression == variable:
        return "variable_rule", sympy.Integer(1)
    if expression.is_number:
        return "constant_rule", sympy.Integer(0)
    if isinstance(expression, sympy.Add):
        return (
            "sum_rule",
            sum(
                (
                    sympy.Derivative(term, variable, evaluate=False)
                    for term in expression.args
                ),
                sympy.Integer(0),
            ),
        )
    if isinstance(expression, sympy.Mul):
        return "product_rule", _product_rule(expression, variable)
    if isinstance(expression, sympy.Pow):
        return "power_rule", _power_rule(expression, variable)
    if expression.func in (
        sympy.sin,
        sympy.cos,
        sympy.tan,
        sympy.asin,
        sympy.acos,
        sympy.atan,
        sympy.sinh,
        sympy.cosh,
        sympy.tanh,
        sympy.exp,
        sympy.log,
        sympy.Abs,
    ):
        return "function_rule", _derivative_target(expression, variable)
    return "chain_rule", _derivative_target(expression, variable)


def _subexpressions(expression: sympy.Expr) -> list[sympy.Expr]:
    """Return direct subexpressions that should receive rule-detail steps."""
    if isinstance(expression, sympy.Add):
        return list(expression.args)
    if isinstance(expression, sympy.Mul):
        return list(expression.args)
    if isinstance(expression, sympy.Pow):
        return [expression.base]
    if expression.args:
        return list(expression.args)
    return []


def _build_steps(
    expression: sympy.Expr,
    variable: sympy.Symbol,
    seen: set[sympy.Expr],
) -> list[DerivativeStep]:
    """Build rule-detail derivative steps recursively."""
    if expression in seen:
        return []
    seen.add(expression)
    rule_name, target = _rule_target(expression, variable)
    before = sympy.Derivative(expression, variable, evaluate=False)
    explanations = {
        "constant_rule": "The derivative of a constant is zero.",
        "variable_rule": "The derivative of the variable with respect to itself is one.",
        "sum_rule": "Differentiate each addend separately.",
        "product_rule": "Use the product rule for the factors.",
        "power_rule": "Use the power and chain rules.",
        "function_rule": "Use the derivative rule for this function.",
        "chain_rule": "Use the chain rule.",
    }
    steps = [
        DerivativeStep(
            rule_name=rule_name,
            explanation=explanations[rule_name],
            justification="The derivative rule preserves the exact derivative.",
            before=before,
            after=target,
        )
    ]
    for subexpression in _subexpressions(expression):
        if subexpression != variable and subexpression.is_number is not True:
            steps.extend(_build_steps(subexpression, variable, seen))
    return steps


def verify_derivative_step(
    step: DerivativeStep, variable: sympy.Symbol
) -> bool:
    """Check one derivative rule target against exact SymPy differentiation."""
    try:
        before = step.before.doit()
        after = step.after.doit()
        return sympy.simplify(before - after) == 0
    except Exception:
        return False


def differentiate(question: str) -> DerivativeResult:
    """Parse and differentiate a supported calculus question."""
    problem = parse_derivative_question(question)
    final_expression = sympy.diff(problem.expression, problem.variable)
    final_step = DerivativeStep(
        rule_name="final_derivative",
        explanation="Differentiate the expression with respect to the variable.",
        justification="The exact derivative is computed and checked.",
        before=sympy.Derivative(
            problem.expression, problem.variable, evaluate=False
        ),
        after=final_expression,
    )
    steps = [final_step]
    steps.extend(_build_steps(problem.expression, problem.variable, set()))
    verified = all(
        verify_derivative_step(step, problem.variable) for step in steps
    )
    if not verified:
        raise CalculusParseError(
            "I could not verify every derivative rule step."
        )
    return DerivativeResult(
        problem=problem,
        steps=steps,
        final_expression=final_expression,
        verified=True,
    )
