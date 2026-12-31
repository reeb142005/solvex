"""Check student-submitted equation lines and explain the first error."""

from dataclasses import dataclass

import sympy

from solvex.mal_rules import diagnose
from solvex.parser import ParseError, parse_equation
from solvex.search import SearchResult, solve
from solvex.state import EquationState, Status, classify
from solvex.verifier import check_solution, check_step, verify_result


@dataclass(frozen=True)
class LineResult:
    """Report whether one submitted equation line follows from the prior line."""

    index: int
    text: str
    valid: bool
    message: str


@dataclass(frozen=True)
class CheckReport:
    """Summarize validated student lines and the first detected error."""

    first_error_index: int | None
    per_line: list[LineResult]
    message: str


def _verified_next_step(state: EquationState) -> str | None:
    """Return a verified next step from A* or BFS, if one is available."""
    for strategy in ("astar", "bfs"):
        result: SearchResult = solve(state, strategy=strategy)
        if not verify_result(state, result).ok or not result.path:
            continue
        step = result.path[0]
        return (
            f"{step.before.pretty()} -> {step.after.pretty()} "
            f"({step.explanation})"
        )
    return None


def _solution_value(state: EquationState) -> sympy.Expr | None:
    """Extract the value from either orientation of a solved equation."""
    if state.lhs == state.var and state.rhs.is_number is True:
        return state.rhs
    if state.rhs == state.var and state.lhs.is_number is True:
        return state.lhs
    return None


def check_work(original_text: str, lines: list[str]) -> CheckReport:
    """Validate consecutive student lines by real solution-set equivalence."""
    try:
        original = parse_equation(original_text)
    except ParseError as error:
        return CheckReport(
            first_error_index=None,
            per_line=[],
            message=f"I couldn't understand the original equation: {error}",
        )

    if not lines:
        return CheckReport(
            first_error_index=None,
            per_line=[],
            message="Submit one or more equation lines to check your work.",
        )

    per_line = []
    previous = original
    for index, line in enumerate(lines):
        try:
            current = parse_equation(line)
        except ParseError as error:
            message = f"Line {index + 1} is not a valid equation: {error}"
            per_line.append(LineResult(index, line, False, message))
            return CheckReport(index, per_line, message)

        if current.var != original.var:
            message = (
                f"Line {index + 1} uses variable {current.var}; "
                f"the original equation uses {original.var}."
            )
            per_line.append(LineResult(index, line, False, message))
            return CheckReport(index, per_line, message)

        step_check = check_step(previous, current)
        if not step_check.ok:
            diagnosis = diagnose(previous, current)
            if diagnosis is not None:
                message = f"Line {index + 1}: {diagnosis.message}"
            else:
                message = (
                    f"Line {index + 1}: This line does not follow from the previous one."
                )
                next_step = _verified_next_step(previous)
                if next_step is not None:
                    message += f" A correct next step is {next_step}."
            per_line.append(LineResult(index, line, False, message))
            return CheckReport(index, per_line, message)

        per_line.append(
            LineResult(index, line, True, f"Line {index + 1} is valid.")
        )
        previous = current

    if classify(previous) is Status.SOLVED:
        value = _solution_value(previous)
        if value is not None and check_solution(original, value):
            return CheckReport(
                first_error_index=None,
                per_line=per_line,
                message=(
                    f"All {len(per_line)} submitted lines are valid. "
                    f"The final answer {previous.var} = {value} is correct."
                ),
            )
        last_index = len(per_line) - 1
        invalid_result = LineResult(
            index=last_index,
            text=lines[last_index],
            valid=False,
            message="The final answer does not satisfy the original equation.",
        )
        per_line[last_index] = invalid_result
        return CheckReport(
            first_error_index=last_index,
            per_line=per_line,
            message=invalid_result.message,
        )

    return CheckReport(
        first_error_index=None,
        per_line=per_line,
        message=f"All {len(per_line)} submitted lines are valid so far.",
    )
