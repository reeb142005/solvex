"""State models for tracking an algebra-solving session."""

from dataclasses import dataclass, field
from enum import Enum

import sympy


@dataclass(frozen=True, eq=False)
class EquationState:
    """Represent an equation or its exact finite real solution set."""

    lhs: sympy.Expr
    rhs: sympy.Expr
    var: sympy.Symbol = field(default_factory=lambda: sympy.Symbol("x"))
    solutions: tuple[sympy.Expr, ...] | None = None
    discriminant: sympy.Expr | None = None

    def __post_init__(self) -> None:
        """Normalize and validate quadratic solution and discriminant metadata."""
        if self.solutions is not None:
            roots = []
            for value in self.solutions:
                root = sympy.sympify(value)
                if root.has(sympy.Float) or root.is_real is not True:
                    raise ValueError("Quadratic roots must be exact real numbers.")
                if not any(sympy.simplify(root - known) == 0 for known in roots):
                    roots.append(root)
            if len(roots) > 2:
                raise ValueError("A quadratic solution set can contain at most two roots.")
            roots.sort(key=sympy.default_sort_key)
            object.__setattr__(self, "solutions", tuple(roots))

        if self.discriminant is not None:
            discriminant = sympy.sympify(self.discriminant)
            if (
                discriminant.has(sympy.Float)
                or discriminant.is_number is not True
                or discriminant.is_real is not True
            ):
                raise ValueError("The discriminant must be an exact real number.")
            object.__setattr__(self, "discriminant", discriminant)

    def __eq__(self, other: object) -> bool:
        """Compare equations by their SymPy structural representations."""
        if not isinstance(other, EquationState):
            return False
        return (
            sympy.srepr(self.lhs),
            sympy.srepr(self.rhs),
            sympy.srepr(self.var),
            tuple(sympy.srepr(root) for root in self.solutions)
            if self.solutions is not None
            else None,
            sympy.srepr(self.discriminant)
            if self.discriminant is not None
            else None,
        ) == (
            sympy.srepr(other.lhs),
            sympy.srepr(other.rhs),
            sympy.srepr(other.var),
            tuple(sympy.srepr(root) for root in other.solutions)
            if other.solutions is not None
            else None,
            sympy.srepr(other.discriminant)
            if other.discriminant is not None
            else None,
        )

    def __hash__(self) -> int:
        """Hash the structural representations used for equality."""
        return hash(
            (
                sympy.srepr(self.lhs),
                sympy.srepr(self.rhs),
                sympy.srepr(self.var),
                tuple(sympy.srepr(root) for root in self.solutions)
                if self.solutions is not None
                else None,
                sympy.srepr(self.discriminant)
                if self.discriminant is not None
                else None,
            )
        )

    def pretty(self) -> str:
        """Return an equation or its finite real roots in readable text."""
        if self.solutions is not None:
            if not self.solutions:
                return f"{self.var} has no real solutions"
            roots = ", ".join(sympy.sstr(root) for root in self.solutions)
            return f"{self.var} = {{{roots}}}"

        equation = f"{sympy.sstr(self.lhs)} = {sympy.sstr(self.rhs)}"
        if self.discriminant is None:
            return equation
        sign = (
            "positive"
            if self.discriminant.is_positive
            else "zero"
            if self.discriminant.is_zero
            else "negative"
        )
        return (
            f"{equation}; discriminant D = {sympy.sstr(self.discriminant)} "
            f"({sign})"
        )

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
    if state.solutions is not None:
        return Status.SOLVED if state.solutions else Status.NO_SOLUTION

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
