"""Command-line interface for SolveX."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from solvex.agent import Request, Response, TutorAgent


class CLIArgumentError(ValueError):
    """Report malformed command-line arguments without argparse's exit code."""


class CLIArgumentParser(argparse.ArgumentParser):
    """Use the application's documented exit code for argument errors."""

    def error(self, message: str) -> None:
        """Raise an input error for main() to report with exit code 1."""
        raise CLIArgumentError(message)


def _build_parser() -> CLIArgumentParser:
    """Create the SolveX command parser."""
    parser = CLIArgumentParser(prog="solvex")
    commands = parser.add_subparsers(dest="command", required=True)

    solve_parser = commands.add_parser("solve")
    solve_parser.add_argument("equation")
    solve_parser.add_argument(
        "--strategy", choices=("astar", "bfs", "greedy"), default="astar"
    )
    solve_parser.add_argument("--stats", action="store_true")

    hint_parser = commands.add_parser("hint")
    hint_parser.add_argument("equation")
    hint_parser.add_argument("--level", type=int, choices=range(1, 5), default=1)

    check_parser = commands.add_parser("check")
    check_parser.add_argument("equation")
    source = check_parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--line", action="append", dest="lines")
    source.add_argument("--file", type=Path)
    differentiate_parser = commands.add_parser("differentiate")
    differentiate_parser.add_argument("question")
    return parser


def _is_unverified_refusal(response: Response) -> bool:
    """Identify failures where the tutor refused to show unverified content."""
    message = response.message.lower()
    return "unverified" in message or ("could not" in message and "verif" in message)


def _show_solve_response(response: Response, show_stats: bool) -> int:
    """Print a solve response and return its documented exit code."""
    if not response.ok:
        print(response.message, file=sys.stderr)
        return 2 if _is_unverified_refusal(response) else 1
    if not response.verified:
        print(response.message, file=sys.stderr)
        return 2

    if response.variable is not None:
        print(f"Solving for: {response.variable}")
    for index, step in enumerate(response.steps, start=1):
        print(
            f"{index}. {step.before.pretty()} -> {step.after.pretty()} [verified]"
        )
        print(f"   {step.explanation}")
        print(f"   Why: {step.justification}")
    print(response.message)

    if show_stats and response.search_stats is not None:
        stats = response.search_stats
        print(
            "Search stats: "
            f"nodes expanded={stats['nodes_expanded']}, "
            f"nodes generated={stats['nodes_generated']}, "
            f"elapsed={stats['elapsed_ms']:.2f} ms, "
            f"strategy={stats['strategy']}"
        )
    return 0


def _show_check_response(response: Response) -> int:
    """Print each checked student line and any diagnosis."""
    if not response.ok:
        print(response.message, file=sys.stderr)
        return 2 if _is_unverified_refusal(response) else 1
    if response.check_report is None:
        print(response.message, file=sys.stderr)
        return 2 if not response.verified else 0

    for line in response.check_report.per_line:
        marker = "valid" if line.valid else "error"
        print(f"{line.index + 1}. [{marker}] {line.text}")
    print(response.check_report.message)
    return 0


def _show_differentiate_response(response: Response) -> int:
    """Print verified calculus derivative steps and the final derivative."""
    if not response.ok or not response.verified:
        print(response.message, file=sys.stderr)
        return 2 if _is_unverified_refusal(response) else 1
    if response.variable is not None:
        print(f"Differentiating with respect to: {response.variable}")
    for index, step in enumerate(response.calculus_steps, start=1):
        print(f"{index}. {step.before} -> {step.after} [verified]")
        print(f"   {step.explanation}")
        print(f"   Why: {step.justification}")
    print(response.message)
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run a SolveX command and return its process exit code."""
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except CLIArgumentError as error:
        parser.print_usage(sys.stderr)
        print(f"solvex: error: {error}", file=sys.stderr)
        return 1

    agent = TutorAgent()
    if args.command == "solve":
        response = agent.handle(
            Request(
                kind="solve",
                equation=args.equation,
                strategy=args.strategy,
            )
        )
        return _show_solve_response(response, args.stats)
    if args.command == "hint":
        response = agent.handle(
            Request(kind="hint", equation=args.equation, hint_level=args.level)
        )
        if not response.ok:
            print(response.message, file=sys.stderr)
            return 2 if _is_unverified_refusal(response) else 1
        if not response.verified:
            print(response.message, file=sys.stderr)
            return 2
        if response.variable is not None:
            print(f"Solving for: {response.variable}")
        print(response.message)
        return 0
    if args.command == "differentiate":
        response = agent.handle(
            Request(kind="differentiate", equation=args.question)
        )
        return _show_differentiate_response(response)

    if args.file is not None:
        try:
            lines = args.file.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError) as error:
            print(f"Could not read student work file: {error}", file=sys.stderr)
            return 1
    else:
        lines = args.lines or []
    response = agent.handle(
        Request(kind="check", equation=args.equation, student_lines=lines)
    )
    return _show_check_response(response)


if __name__ == "__main__":
    raise SystemExit(main())
