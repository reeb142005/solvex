"""Checking and feedback utilities for student-submitted algebra steps."""

from solvex.state import EquationState


def check_work(state: EquationState, student_lines: list[str]) -> str:
    """Check student lines and diagnose the first incorrect transformation."""
    raise NotImplementedError("Student-work checking is not implemented yet.")
