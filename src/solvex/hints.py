"""Hint generation for guiding students through algebra problems."""

from solvex.state import EquationState


def get_hint(state: EquationState, hint_level: int) -> str:
    """Return a hint for an equation at the requested level."""
    raise NotImplementedError("Hint generation is not implemented yet.")
