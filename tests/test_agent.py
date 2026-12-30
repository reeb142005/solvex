"""Tests for tutor-agent routing and verified response policy."""

import pytest

from solvex.agent import Request, TutorAgent
from solvex.hints import Hint
from solvex.parser import parse_equation
from solvex.search import SearchResult
from solvex.state import EquationState, Status, Step
from solvex.student_checker import CheckReport


def test_agent_returns_verified_solution() -> None:
    response = TutorAgent().handle(Request(kind="solve", equation="2x+3=11"))

    assert response.ok
    assert response.verified
    assert response.status is Status.SOLVED
    assert response.message == "Solution: x = 4"
    assert response.steps
    assert "ASTAR verification passed." in response.trace
    assert response.search_stats is not None
    assert response.search_stats["strategy"] == "astar"


def test_agent_uses_requested_strategy_and_optional_rewording(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import solvex.agent

    monkeypatch.setattr(
        solvex.agent.llm,
        "explain_steps",
        lambda steps: ["A friendly verified rewording." for _step in steps],
    )

    response = TutorAgent().handle(
        Request(
            kind="solve",
            equation="2x+3=11",
            strategy="bfs",
            use_llm_explanations=True,
        )
    )

    assert response.ok and response.verified
    assert response.search_stats is not None
    assert response.search_stats["strategy"] == "bfs"
    assert all(
        step.explanation == "A friendly verified rewording."
        for step in response.steps
    )


def test_agent_returns_friendly_parse_error() -> None:
    response = TutorAgent().handle(Request(kind="solve", equation="x + = 3"))

    assert not response.ok
    assert not response.verified
    assert response.status is Status.UNSOLVED
    assert response.steps == []
    assert "understand" in response.message
    assert any("Parsing failed" in item for item in response.trace)


def test_agent_rejects_non_linear_input() -> None:
    response = TutorAgent().handle(Request(kind="solve", equation="x^3=4"))

    assert not response.ok
    assert not response.verified
    assert response.status is Status.UNSOLVED
    assert response.steps == []
    assert "linear and quadratic" in response.message


def test_agent_solves_quadratic_and_reports_every_verified_root() -> None:
    response = TutorAgent().handle(Request(kind="solve", equation="x^2-2=0"))

    assert response.ok
    assert response.verified
    assert response.status is Status.SOLVED
    assert response.message == "Solutions: x = {-sqrt(2), sqrt(2)}"
    assert [step.rule_name for step in response.steps] == [
        "quadratic_discriminant",
        "quadratic_formula",
    ]


def test_agent_discards_unverified_steps_after_astar_and_bfs_fail() -> None:
    original = parse_equation("2x=8")
    wrong_final = parse_equation("x=3")
    wrong_step = Step(
        rule_name="wrong",
        explanation="Incorrect step",
        justification="",
        before=original,
        after=wrong_final,
    )
    wrong_result = SearchResult(
        status=Status.SOLVED,
        path=[wrong_step],
        nodes_expanded=1,
        nodes_generated=2,
        max_frontier=1,
        elapsed_ms=0.1,
        strategy="injected",
        hit_limit=False,
    )
    strategies: list[str] = []

    def faulty_search(
        equation: EquationState, *, strategy: str
    ) -> SearchResult:
        strategies.append(strategy)
        return wrong_result

    response = TutorAgent(search_fn=faulty_search).handle(
        Request(kind="solve", equation="2x=8")
    )

    assert strategies == ["astar", "bfs"]
    assert not response.ok
    assert not response.verified
    assert response.steps == []
    assert response.message == "I could not verify a solution, so I will not show one"
    assert "ASTAR verification failed." in response.trace
    assert "BFS verification failed." in response.trace
    assert "BFS result failed verification; no steps will be shown." in response.trace


def test_agent_routes_hint_and_check_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    import solvex.hints
    import solvex.student_checker

    monkeypatch.setattr(
        solvex.hints, "get_hint", lambda state, level: Hint(level, f"Hint {level}", None)
    )
    monkeypatch.setattr(
        solvex.student_checker,
        "check_work",
        lambda text, lines: CheckReport(
            None, [], f"Checked {len(lines)} lines"
        ),
    )

    hint = TutorAgent().handle(Request(kind="hint", equation="2x+3=11", hint_level=2))
    check = TutorAgent().handle(
        Request(
            kind="check",
            equation="2x+3=11",
            student_lines=["2x+3=11", "2x=8"],
        )
    )

    assert hint.ok and hint.message == "Hint 2"
    assert hint.verified
    assert check.ok and check.message == "Checked 2 lines"
    assert check.verified


def test_agent_checks_student_work() -> None:
    agent = TutorAgent()

    check = agent.handle(
        Request(kind="check", equation="2x+3=11", student_lines=["2x=8"])
    )

    assert check.ok
    assert check.verified
    assert "All 1 submitted lines are valid" in check.message


def test_request_uses_independent_student_line_lists() -> None:
    first = Request(kind="check", equation="x=1")
    second = Request(kind="check", equation="x=1")
    first.student_lines.append("x=1")

    assert second.student_lines == []


def test_agent_can_verify_equation_solved_without_search_steps() -> None:
    response = TutorAgent().handle(Request(kind="solve", equation="x=1"))

    assert response.ok
    assert response.verified
    assert response.status is Status.SOLVED
    assert response.steps == []
    assert response.message == "Solution: x = 1"
