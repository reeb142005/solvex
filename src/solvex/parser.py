"""Parse and validate supported school-algebra equations."""

import re
from string import ascii_lowercase

import sympy
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    rationalize,
    standard_transformations,
)
from sympy.polys.polyerrors import PolynomialError

from solvex.state import EquationState

_ALLOWED_INPUT = re.compile(r"[0-9a-z+\-*/^().= ]+")
_TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
    rationalize,
)
_PARSE_GLOBALS = {
    "__builtins__": {},
    "Float": sympy.Float,
    "Integer": sympy.Integer,
    "Rational": sympy.Rational,
    "Symbol": sympy.Symbol,
}
_LOCAL_SYMBOLS = {
    letter: sympy.Symbol(letter) for letter in ascii_lowercase
}


class ParseError(ValueError):
    """Raised when an equation is empty, unsafe, or outside the supported syntax."""


def parse_equation(text: str) -> EquationState:
    """Parse a whitelisted equation into exact SymPy expressions."""
    normalized = " ".join(text.split())
    if not normalized:
        raise ParseError("Equation cannot be empty.")

    if not _ALLOWED_INPUT.fullmatch(normalized):
        invalid_characters = set(normalized) - set("0123456789abcdefghijklmnopqrstuvwxyz+-*/^().= ")
        if any(char.isupper() for char in normalized):
            raise ParseError(
                "Uppercase letters are not supported; use a lowercase variable."
            )
        if invalid_characters and all(char.isalpha() for char in invalid_characters):
            raise ParseError("Only lowercase letters a-z are supported.")
        raise ParseError("Equation contains an illegal character.")

    for index, character in enumerate(normalized):
        if character != ".":
            continue
        previous_is_dot = index > 0 and normalized[index - 1] == "."
        next_is_dot = index + 1 < len(normalized) and normalized[index + 1] == "."
        previous_is_digit = index > 0 and normalized[index - 1].isdigit()
        next_is_digit = index + 1 < len(normalized) and normalized[index + 1].isdigit()
        if previous_is_dot or next_is_dot or not (previous_is_digit or next_is_digit):
            raise ParseError("A decimal point must be part of a number.")

    equal_signs = normalized.count("=")
    if equal_signs == 0:
        raise ParseError("Equation is missing '='.")
    if equal_signs > 1:
        raise ParseError("Equation contains multiple '=' signs.")

    left_text, right_text = normalized.split("=", maxsplit=1)
    if not left_text.strip() or not right_text.strip():
        raise ParseError("Both sides of the equation must be non-empty.")

    detected_letters = set(re.findall(r"[a-z]", normalized))
    if len(detected_letters) > 1:
        names = sorted(detected_letters)
        found = ", ".join(names[:-1]) + " and " + names[-1]
        raise ParseError(
            "SolveX supports one variable per equation; "
            f"I found {found}"
        )
    detected_variable = (
        sympy.Symbol(next(iter(detected_letters)))
        if detected_letters
        else None
    )

    # Prevent Python tokenization from mistaking the coefficient in 0x for hex.
    left_text = re.sub(r"(?<!\d)0(?=[a-z])", "0*", left_text)
    right_text = re.sub(r"(?<!\d)0(?=[a-z])", "0*", right_text)
    try:
        lhs = parse_expr(
            left_text,
            local_dict=_LOCAL_SYMBOLS,
            global_dict=_PARSE_GLOBALS,
            transformations=_TRANSFORMATIONS,
        )
        rhs = parse_expr(
            right_text,
            local_dict=_LOCAL_SYMBOLS,
            global_dict=_PARSE_GLOBALS,
            transformations=_TRANSFORMATIONS,
        )
    except Exception as error:
        raise ParseError("Equation contains an invalid expression.") from error

    for expression in (lhs, rhs):
        if expression.has(sympy.zoo, sympy.nan, sympy.oo):
            raise ParseError("Equation cannot contain infinity or undefined values.")

    symbols = lhs.free_symbols | rhs.free_symbols
    if detected_variable is None:
        truth = sympy.simplify(lhs - rhs) == 0
        statement = "true" if truth else "false"
        raise ParseError(
            f"There is no variable. This statement is {statement}."
        )
    if symbols and symbols != {detected_variable}:
        names = sorted(str(symbol) for symbol in symbols)
        found = ", ".join(names[:-1]) + " and " + names[-1]
        raise ParseError(
            "SolveX supports one variable per equation; "
            f"I found {found}"
        )

    return EquationState(lhs=lhs, rhs=rhs, var=detected_variable)


def is_linear(state: EquationState) -> bool:
    """Return whether the equation reduces to a polynomial of degree at most one."""
    try:
        return sympy.Poly(state.lhs - state.rhs, state.var).degree() <= 1
    except PolynomialError:
        return False


def is_supported_equation(state: EquationState) -> bool:
    """Return whether the equation is polynomial and at most quadratic."""
    try:
        return sympy.Poly(state.lhs - state.rhs, state.var).degree() <= 2
    except PolynomialError:
        return False
