"""Verify graceful tutor responses for unusual and invalid equations."""

import pytest

from solvex.agent import Request, TutorAgent
from solvex.state import Status
from solvex.verifier import check_step


@pytest.mark.parametrize(
    ("equation", "expected_status", "expected_ok"),
    [
        ("0x=5", Status.NO_SOLUTION, True),
        ("2x+1=2x+1", Status.INFINITE, True),
        ("0x=0", Status.INFINITE, True),
        ("x=x", Status.INFINITE, True),
        ("1000000000000*x=2000000000000", Status.SOLVED, True),
        (f"{'('*80}x+1{')'*80}=2", Status.SOLVED, True),
        ("   ", Status.UNSOLVED, False),
        ("π+1=2", Status.UNSOLVED, False),
        ("2x+3", Status.UNSOLVED, False),
        ("x^3=4", Status.UNSOLVED, False),
        ("1/0 = x", Status.UNSOLVED, False),
        ("!" * 300, Status.UNSOLVED, False),
    ],
)
def test_agent_handles_edge_cases_without_exposing_unverified_steps(
    equation: str, expected_status: Status, expected_ok: bool
) -> None:
    response = TutorAgent().handle(Request(kind="solve", equation=equation))

    assert response.status is expected_status
    assert response.ok is expected_ok
    assert response.message.strip()
    assert "Traceback" not in response.message
    assert not response.steps or response.verified
    assert all(check_step(step.before, step.after).ok for step in response.steps)
