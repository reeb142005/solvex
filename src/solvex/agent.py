"""Orchestrate parsing, solving, verification, hints, and work checking."""

import logging
from dataclasses import dataclass, field, replace
from typing import Callable, Literal

from solvex import hints, llm, student_checker
from solvex.parser import ParseError, is_supported_equation, parse_equation
from solvex.search import SearchResult, SearchStrategy, solve
from solvex.state import EquationState, Status, Step, classify
from solvex.student_checker import CheckReport
from solvex.verifier import VerificationReport, verify_result

RequestKind = Literal["solve", "hint", "check"]
SearchFunction = Callable[..., SearchResult]
SearchStats = dict[str, int | float | str | bool]
LOGGER = logging.getLogger(__name__)


@dataclass
class Request:
    """Represent one student request to the tutor agent."""

    kind: RequestKind
    equation: str
    hint_level: int = 1
    student_lines: list[str] = field(default_factory=list)
    strategy: SearchStrategy = "astar"
    use_llm_explanations: bool = False


@dataclass
class Response:
    """Represent the tutor's response and its verification trace."""

    ok: bool
    kind: RequestKind
    status: Status
    steps: list[Step]
    message: str
    verified: bool
    trace: list[str]
    search_stats: SearchStats | None
    check_report: CheckReport | None = None


class TutorAgent:
    """Coordinate verified tutoring using a PEAS agent model.

    Performance = correct final answer, every shown step verified, few steps,
    and useful hints. Environment = a student typing equations or their own
    working. Actuators = displaying steps, hints, and diagnoses. Sensors = the
    typed text, requested hint level, and the student's lines.
    """

    def __init__(self, search_fn: SearchFunction = solve) -> None:
        """Create a tutor agent with an injectable equation search function."""
        self._search_fn = search_fn

    def handle(self, request: Request) -> Response:
        """Handle a request without exposing unverified solver steps."""
        trace = ["Parsing the equation."]
        try:
            equation = parse_equation(request.equation)
        except ParseError as error:
            trace.append(f"Parsing failed: {error}")
            return Response(
                ok=False,
                kind=request.kind,
                status=Status.UNSOLVED,
                steps=[],
                message=f"I couldn't understand that equation: {error}",
                verified=False,
                trace=trace,
                search_stats=None,
            )

        trace.append("Equation parsed successfully.")
        if not is_supported_equation(equation):
            trace.append(
                "Rejected the equation because its degree or form is unsupported."
            )
            return Response(
                ok=False,
                kind=request.kind,
                status=Status.UNSOLVED,
                steps=[],
                message=(
                    "This equation is not supported; SolveX currently supports "
                    "linear and quadratic equations in x."
                ),
                verified=False,
                trace=trace,
                search_stats=None,
            )

        if request.kind == "hint":
            trace.append(f"Requesting a hint at level {request.hint_level}.")
            try:
                hint = hints.get_hint(equation, request.hint_level)
            except hints.HintVerificationError as error:
                trace.append(f"Hint could not be verified: {error}")
                return Response(
                    ok=False,
                    kind=request.kind,
                    status=Status.UNSOLVED,
                    steps=[],
                    message=str(error),
                    verified=False,
                    trace=trace,
                    search_stats=None,
                )
            except NotImplementedError:
                trace.append("Hint generation is not implemented.")
                return Response(
                    ok=False,
                    kind=request.kind,
                    status=Status.UNSOLVED,
                    steps=[],
                    message="Hint generation is not implemented yet.",
                    verified=False,
                    trace=trace,
                    search_stats=None,
                )
            trace.append("Hint generation completed.")
            return Response(
                ok=True,
                kind=request.kind,
                status=classify(equation),
                steps=[],
                message=hint.text,
                verified=True,
                trace=trace,
                search_stats=None,
            )

        if request.kind == "check":
            trace.append(
                f"Checking {len(request.student_lines)} student solution lines."
            )
            try:
                report = student_checker.check_work(
                    request.equation, request.student_lines
                )
            except NotImplementedError:
                trace.append("Student-work checking is not implemented.")
                return Response(
                    ok=False,
                    kind=request.kind,
                    status=Status.UNSOLVED,
                    steps=[],
                    message="Checking student work is not implemented yet.",
                    verified=False,
                    trace=trace,
                    search_stats=None,
                )
            trace.append("Student-work checking completed.")
            if report.first_error_index is None:
                trace.append("All submitted student lines were accepted.")
            else:
                trace.append(
                    f"Student work has an error at line {report.first_error_index + 1}."
                )
            return Response(
                ok=True,
                kind=request.kind,
                status=classify(equation),
                steps=[],
                message=report.message,
                verified=True,
                trace=trace,
                search_stats=None,
                check_report=report,
            )

        result, report = self._search_and_verify(equation, request.strategy, trace)
        if not report.ok:
            if request.strategy != "bfs":
                trace.append(
                    f"{request.strategy.upper()} result failed verification; retrying with BFS."
                )
                result, report = self._search_and_verify(equation, "bfs", trace)

        if not report.ok:
            trace.append("BFS result failed verification; no steps will be shown.")
            return Response(
                ok=False,
                kind=request.kind,
                status=Status.UNSOLVED,
                steps=[],
                message="I could not verify a solution, so I will not show one",
                verified=False,
                trace=trace,
                search_stats=self._search_stats(result),
            )

        trace.append(f"The {result.strategy.upper()} result was verified.")
        steps = list(result.path)
        if request.use_llm_explanations and steps:
            try:
                explanations = llm.explain_steps(steps)
            except llm.LLMConfigurationError as error:
                LOGGER.warning(
                    "LLM configuration is invalid; using templates: %s", error
                )
                trace.append("LLM explanations unavailable; using stored explanations.")
            else:
                steps = [
                    replace(step, explanation=explanation)
                    for step, explanation in zip(steps, explanations)
                ]
                trace.append(
                    "Optional LLM rewording was requested; verified steps were retained."
                )

        message = self._final_message(equation, result)
        return Response(
            ok=True,
            kind=request.kind,
            status=result.status,
            steps=steps,
            message=message,
            verified=True,
            trace=trace,
            search_stats=self._search_stats(result),
        )

    def _search_and_verify(
        self, equation: EquationState, strategy: str, trace: list[str]
    ) -> tuple[SearchResult, VerificationReport]:
        """Run one search attempt and independently verify its result."""
        trace.append(f"Running {strategy.upper()} search.")
        result = self._search_fn(equation, strategy=strategy)
        trace.append(f"Verifying the {strategy.upper()} result.")
        report = verify_result(equation, result)
        if report.ok:
            trace.append(f"{strategy.upper()} verification passed.")
        else:
            trace.append(f"{strategy.upper()} verification failed.")
            trace.extend(report.messages)
        return result, report

    @staticmethod
    def _search_stats(result: SearchResult) -> SearchStats:
        """Extract scalar search metrics for the response."""
        return {
            "strategy": result.strategy,
            "nodes_expanded": result.nodes_expanded,
            "nodes_generated": result.nodes_generated,
            "max_frontier": result.max_frontier,
            "elapsed_ms": result.elapsed_ms,
            "hit_limit": result.hit_limit,
        }

    @staticmethod
    def _final_message(equation: EquationState, result: SearchResult) -> str:
        """Format the verified terminal answer."""
        final_state = result.path[-1].after if result.path else equation
        if result.status is Status.SOLVED:
            if final_state.solutions is not None:
                roots = ", ".join(str(root) for root in final_state.solutions)
                if len(final_state.solutions) == 1:
                    return f"Solution: {final_state.var} = {roots}"
                return f"Solutions: {final_state.var} = {{{roots}}}"
            value = (
                final_state.rhs
                if final_state.lhs == final_state.var
                else final_state.lhs
            )
            return f"Solution: {final_state.var} = {value}"
        if result.status is Status.NO_SOLUTION:
            return "This equation has no solution."
        if result.status is Status.INFINITE:
            return "Every real number is a solution."
        return "The equation could not be solved."
