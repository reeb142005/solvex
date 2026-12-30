"""State models for tracking an algebra-solving session."""

from dataclasses import dataclass, field
from enum import Enum

import sympy


@dataclass(frozen=True, eq=False)
class EquationState:
    """Represent both sides of an equation and its solving variable."""

    lhs: sympy.Expr
    rhs: sympy.Expr
    var: sympy.Symbol = field(default_factory=lambda: sympy.Symbol("x"))

    def __eq__(self, other: object) -> bool:
        """Compare equations by their SymPy structural representations."""
        if not isinstance(other, EquationState):
            return False
        return (
            sympy.srepr(self.lhs),
            sympy.srepr(self.rhs),
            sympy.srepr(self.var),
        ) == (
            sympy.srepr(other.lhs),
            sympy.srepr(other.rhs),
            sympy.srepr(other.var),
        )

    def __hash__(self) -> int:
        """Hash the structural representations used for equality."""
        return hash(
            (sympy.srepr(self.lhs), sympy.srepr(self.rhs), sympy.srepr(self.var))
        )

    def pretty(self) -> str:
        """Return the equation in standard SymPy text form."""
        return f"{sympy.sstr(self.lhs)} = {sympy.sstr(self.rhs)}"

    def as_eq(self) -> sympy.Equality:
        """Return an unevaluated SymPy equality."""
        return sympy.Eq(self.lhs, self.rhs, evaluate=False)


@dataclass(frozen=True)
class Step:
    """Describe one verified transformation between equation states."""

    rule_name: str
    explanation: str
    justification: str
    before: EquationState
    after: EquationState


class Status(Enum):
    """Classify an equation's current solving state."""

    SOLVED = "solved"
    NO_SOLUTION = "no_solution"
    INFINITE = "infinite"
    UNSOLVED = "unsolved"


def classify(state: EquationState) -> Status:
    """Classify solved equations and variable-free contradictions or identities."""
    if state.lhs == state.var and state.rhs.is_number is True:
        return Status.SOLVED
    if state.rhs == state.var and state.lhs.is_number is True:
        return Status.SOLVED

    difference = sympy.expand(state.lhs - state.rhs)
    if not difference.has(state.var) and difference.is_number is True:
        if difference.is_zero is True:
            return Status.INFINITE
        if difference.is_zero is False:
            return Status.NO_SOLUTION

    return Status.UNSOLVED
