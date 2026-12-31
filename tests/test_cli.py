"""Tests for the SolveX command-line interface."""

from pathlib import Path

import pytest

import solvex.cli as cli
from solvex.agent import Response
from solvex.state import Status


@pytest.mark.parametrize("strategy", ["astar", "bfs", "greedy"])
def test_solve_subcommand_prints_verified_steps_and_stats(
    strategy: str, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = cli.main(
        [
            "solve",
            "2x+3=11",
            "--strategy",
            strategy,
            "--stats",
        ]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "[verified]" in output
    assert "Solution: x = 4" in output
    assert "nodes expanded=" in output
    assert "nodes generated=" in output
    assert "elapsed=" in output
    assert f"strategy={strategy}" in output


def test_hint_subcommand_prints_the_requested_level(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = cli.main(["hint", "2x+3=11", "--level", "2"])

    assert exit_code == 0
    assert "Next rule:" in capsys.readouterr().out


def test_differentiate_subcommand_prints_verified_steps(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = cli.main(["differentiate", "d/dx(x^2)"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "Differentiating with respect to: x" in output
    assert "[verified]" in output
    assert "Derivative: x = 2*x" in output


@pytest.mark.parametrize(
    ("equation", "variable", "answer"),
    [
        ("2y+3=11", "y", "Solution: y = 4"),
        ("3(t-2)=t+4", "t", "Solution: t = 5"),
    ],
)
def test_solve_subcommand_accepts_y_and_t(
    equation: str,
    variable: str,
    answer: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = cli.main(["solve", equation, "--strategy", "astar"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert f"Solving for: {variable}" in output
    assert answer in output


def test_check_subcommand_accepts_repeated_lines(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = cli.main(
        ["check", "2x+3=11", "--line", "2x=8", "--line", "x=4"]
    )

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "1. [valid] 2x=8" in output
    assert "2. [valid] x=4" in output
    assert "final answer x = 4 is correct" in output


def test_check_subcommand_reads_lines_from_a_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    work_file = tmp_path / "work.txt"
    work_file.write_text("2x=8\nx=4\n", encoding="utf-8")

    exit_code = cli.main(["check", "2x+3=11", "--file", str(work_file)])

    assert exit_code == 0
    assert "[valid] x=4" in capsys.readouterr().out


def test_invalid_equation_returns_user_input_exit_code(
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = cli.main(["solve", "not an equation"])

    assert exit_code == 1
    assert "couldn't understand" in capsys.readouterr().err


def test_unverified_refusal_returns_exit_code_two(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    response = Response(
        ok=False,
        kind="solve",
        status=Status.UNSOLVED,
        steps=[],
        message="I could not verify a solution, so I will not show one",
        verified=False,
        trace=[],
        search_stats=None,
    )

    class RefusingAgent:
        def handle(self, _request: object) -> Response:
            return response

    monkeypatch.setattr(cli, "TutorAgent", RefusingAgent)
    exit_code = cli.main(["solve", "2x=8"])

    assert exit_code == 2
    assert response.message in capsys.readouterr().err


@pytest.mark.parametrize("arguments", [["solve"], ["solve", "x=2", "--strategy", "dfs"]])
def test_malformed_arguments_return_user_input_exit_code(
    arguments: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(arguments) == 1
    assert "error:" in capsys.readouterr().err
