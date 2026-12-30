"""Heuristics for guiding algebra problem-solving search."""

from solvex.state import EquationState


def estimate(_state: EquationState) -> int:
    """Return a zero heuristic until a domain-specific estimate is available."""
    return 0
