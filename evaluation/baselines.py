"""Comparable SolveX and LLM-only evaluation baselines."""

from __future__ import annotations

import hashlib
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import date
from fractions import Fraction
from pathlib import Path
from time import perf_counter
from typing import Callable

import sympy
from sympy.polys.polyerrors import PolynomialError

from solvex.llm import (
    GeminiLLMClient,
    LLMConfigurationError,
    LLMError,
    LLMClient,
    create_client_from_env,
)
from solvex.parser import ParseError, parse_equation
from solvex.rules import RULES
from solvex.search import SearchResult, solve
from solvex.state import EquationState, Status, Step, classify
from solvex.verifier import check_step, verify_result

LOGGER = logging.getLogger(__name__)
CACHE_DIRECTORY = Path(__file__).resolve().parent / "cache"
_STEP_NUMBER_PREFIX = re.compile(r"^\s*(?:(?:step)\s*)?\d+[\.\):]\s*", re.IGNORECASE)
_STEP_SEPARATOR = re.compile(r"\s*(?:->|=>|→)\s*")


@dataclass(frozen=True)
class BaselineResult:
    """Contain a baseline answer, transitions, timing, and validation details."""

    final_answer: str | None
    steps: list[tuple[str, str]]
    seconds: float
    status: str
    step_validity: list[bool] = field(default_factory=list)
    message: str | None = None
    skipped: bool = False
    model_name: str | None = None
    model_date: str | None = None
    nodes_expanded: int | None = None
    unverified_outputs_shown: int = 0


def _step_strings(path: list[Step]) -> list[tuple[str, str]]:
    """Format a path as the common before/after string pairs."""
    return [(step.before.pretty(), step.after.pretty()) for step in path]


def _measure_step_validity(steps: list[tuple[str, str]]) -> list[bool]:
    """Check all baseline transitions using the independent step verifier."""
    validity = []
    for before_text, after_text in steps:
        try:
            before = parse_equation(before_text)
            after = parse_equation(after_text)
        except ParseError:
            validity.append(False)
            continue
        validity.append(check_step(before, after).ok)
    return validity


def _make_result(
    initial: EquationState, result: SearchResult, seconds: float
) -> BaselineResult:
    """Convert a SolveX search result to the common benchmark shape."""
    proposed_steps = _step_strings(result.path)
    step_validity = [
        check_step(step.before, step.after).ok for step in result.path
    ]
    verification = verify_result(initial, result)
    if not verification.ok:
        return BaselineResult(
            final_answer=None,
            steps=[],
            seconds=seconds,
            status="refused_unverified",
            step_validity=step_validity,
            message="SolveX refused to show an unverified search result.",
            nodes_expanded=(
                result.nodes_expanded
                if result.strategy in ("astar", "bfs")
                else None
            ),
        )

    steps = proposed_steps
    final_state = result.path[-1].after if result.path else initial
    answer = None
    if result.status is Status.SOLVED:
        if final_state.solutions is not None:
            answer = "{" + ", ".join(str(root) for root in final_state.solutions) + "}"
        else:
            value = (
                final_state.rhs
                if final_state.lhs == final_state.var
                else final_state.lhs
            )
            answer = str(value)
    message = (
        "Search reached its node limit."
        if result.hit_limit
        else None
    )
    return BaselineResult(
        final_answer=answer,
        steps=steps,
        seconds=seconds,
        status=result.status.value,
        step_validity=step_validity,
        message=message,
        nodes_expanded=(
            result.nodes_expanded if result.strategy in ("astar", "bfs") else None
        ),
    )


def _run_solvex(
    problem_text: str,
    solver: Callable[[EquationState], SearchResult],
) -> BaselineResult:
    """Run one native solver and convert parse failures to result values."""
    started_at = perf_counter()
    try:
        initial = parse_equation(problem_text)
    except ParseError as error:
        return BaselineResult(
            final_answer=None,
            steps=[],
            seconds=perf_counter() - started_at,
            status="invalid",
            message=str(error),
        )
    return _make_result(initial, solver(initial), perf_counter() - started_at)


def solve_fixed_order(
    initial: EquationState, max_steps: int = 50
) -> SearchResult:
    """Solve by repeatedly applying the first successor in fixed rule order."""
    if max_steps < 0:
        raise ValueError("max_steps must be non-negative")

    started_at = perf_counter()
    state = initial
    path: list[Step] = []
    nodes_generated = 1
    status = classify(state)

    while status is Status.UNSOLVED and len(path) < max_steps:
        next_transition = None
        try:
            is_quadratic = (
                sympy.Poly(state.lhs - state.rhs, state.var).degree() == 2
            )
        except PolynomialError:
            is_quadratic = False
        if is_quadratic:
            priority = (
                "zero_product_property",
                "factor_quadratic",
                "distribute_brackets",
                "combine_like_terms",
                "clear_fractions",
                "move_all_terms_left",
                "quadratic_discriminant",
                "quadratic_formula",
            )
            ordered_rules = sorted(
                RULES,
                key=lambda rule: (
                    priority.index(rule.name)
                    if rule.name in priority
                    else len(priority)
                ),
            )
        else:
            ordered_rules = RULES
        for rule in ordered_rules:
            if not rule.precondition(state):
                continue
            successors = rule.apply(state)
            if successors:
                next_transition = (rule, successors[0][0], successors[0][1])
                break

        if next_transition is None:
            break

        rule, next_state, explanation = next_transition
        path.append(
            Step(
                rule_name=rule.name,
                explanation=explanation,
                justification=rule.justification,
                before=state,
                after=next_state,
            )
        )
        nodes_generated += 1
        state = next_state
        status = classify(state)

    hit_limit = status is Status.UNSOLVED and len(path) >= max_steps
    return SearchResult(
        status=status,
        path=path,
        nodes_expanded=len(path),
        nodes_generated=nodes_generated,
        max_frontier=1,
        elapsed_ms=(perf_counter() - started_at) * 1000,
        strategy="fixed_order",
        hit_limit=hit_limit,
    )


class AStarBaseline:
    """Run the verified SolveX system using A* search."""

    def run(self, problem_text: str) -> BaselineResult:
        """Solve problem_text with A* and return the shared result shape."""
        return _run_solvex(
            problem_text, lambda initial: solve(initial, strategy="astar")
        )


class BFSBaseline:
    """Run the verified SolveX system using breadth-first search."""

    def run(self, problem_text: str) -> BaselineResult:
        """Solve problem_text with BFS and return the shared result shape."""
        return _run_solvex(
            problem_text, lambda initial: solve(initial, strategy="bfs")
        )


class FixedOrderBaseline:
    """Run the deterministic no-search rule solver."""

    def __init__(self, max_steps: int = 50) -> None:
        """Create a fixed-order solver with a finite step limit."""
        self._max_steps = max_steps

    def run(self, problem_text: str) -> BaselineResult:
        """Solve problem_text by applying the first available rule."""
        return _run_solvex(
            problem_text,
            lambda initial: solve_fixed_order(initial, max_steps=self._max_steps),
        )


def _extract_json_object(response: str) -> dict[str, object] | None:
    """Find a JSON object in a response, allowing surrounding prose or fences."""
    decoder = json.JSONDecoder()
    for index, character in enumerate(response):
        if character != "{":
            continue
        try:
            payload, _end = decoder.raw_decode(response[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            return payload
    return None


def _parse_llm_step(value: object) -> tuple[str, str] | None:
    """Parse one model step as a before/after transition."""
    if isinstance(value, dict):
        before = value.get("before")
        after = value.get("after")
        if isinstance(before, str) and isinstance(after, str):
            return before.strip(), after.strip()
        return None
    if not isinstance(value, str):
        return None

    text = _STEP_NUMBER_PREFIX.sub("", value, count=1)
    parts = _STEP_SEPARATOR.split(text)
    if len(parts) != 2 or not all(part.strip() for part in parts):
        return None
    return parts[0].strip(), parts[1].strip()


def _parse_llm_steps(
    problem_text: str, values: list[object]
) -> tuple[list[tuple[str, str]], list[bool]]:
    """Parse model transitions and mark unparsable or inequivalent steps invalid."""
    steps: list[tuple[str, str]] = []
    validity: list[bool] = []
    for value in values:
        parsed_step = _parse_llm_step(value)
        if parsed_step is None:
            raw_after = value if isinstance(value, str) else json.dumps(value)
            steps.append((problem_text, raw_after))
            validity.append(False)
            continue

        steps.append(parsed_step)
        before_text, after_text = parsed_step
        try:
            before = parse_equation(before_text)
            after = parse_equation(after_text)
        except ParseError:
            validity.append(False)
            continue
        validity.append(check_step(before, after).ok)
    return steps, validity


def _normalize_llm_answer(answer: str) -> tuple[str | None, str]:
    """Normalize exact numeric answers and common terminal classifications."""
    normalized = answer.strip()
    lowered = normalized.lower().replace("_", " ").replace("-", " ")
    if "no solution" in lowered or "no solutions" in lowered:
        return None, "no_solution"
    if any(
        phrase in lowered
        for phrase in ("infinite", "all real numbers", "every real number")
    ):
        return None, "infinite"
    if "invalid" in lowered or "not an equation" in lowered:
        return None, "invalid"

    candidate = normalized
    if "=" in candidate:
        left, right = candidate.split("=", maxsplit=1)
        if (
            left.strip().lower() == "x"
            and right.strip().startswith("{")
            and right.strip().endswith("}")
        ):
            candidate = right.strip()
    explicitly_set = candidate.startswith("{") and candidate.endswith("}")
    if explicitly_set:
        candidate = candidate[1:-1]
    parts = re.split(r",|\bor\b", candidate, flags=re.IGNORECASE)
    candidates = []
    for part in parts:
        part = part.strip()
        if "=" in part:
            left, right = part.split("=", maxsplit=1)
            if left.strip().lower() == "x":
                part = right.strip()
            elif right.strip().lower() == "x":
                part = left.strip()
        candidates.append(part.strip())

    if len(candidates) > 1 or explicitly_set:
        try:
            values = sorted(
                {Fraction(value.replace(" ", "")) for value in candidates}
            )
        except (ValueError, ZeroDivisionError):
            return normalized or None, "unknown"
        rendered = ", ".join(
            str(value.numerator)
            if value.denominator == 1
            else f"{value.numerator}/{value.denominator}"
            for value in values
        )
        return "{" + rendered + "}", "solved"

    try:
        value = Fraction(candidates[0].replace(" ", ""))
    except (ValueError, ZeroDivisionError):
        return normalized or None, "unknown"
    exact_answer = (
        str(value.numerator)
        if value.denominator == 1
        else f"{value.numerator}/{value.denominator}"
    )
    return exact_answer, "solved"


def _cache_path(cache_dir: Path, prompt: str, model_name: str) -> Path:
    """Build a credential-free, deterministic cache key."""
    cache_key = f"{model_name}\0temperature=0\0{prompt}"
    digest = hashlib.sha256(cache_key.encode("utf-8")).hexdigest()
    return cache_dir / f"{digest}.json"


def _read_cache(path: Path, model_name: str) -> tuple[str, str] | None:
    """Return a compatible cached response and generation date, if present."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        LOGGER.warning("Ignoring unreadable LLM cache entry %s: %s", path, error)
        return None
    if (
        not isinstance(payload, dict)
        or payload.get("model_name") != model_name
        or payload.get("temperature") != 0
        or not isinstance(payload.get("response"), str)
        or not isinstance(payload.get("model_date"), str)
    ):
        return None
    return payload["response"], payload["model_date"]


def _write_cache(
    path: Path, response: str, model_name: str, model_date: str
) -> None:
    """Persist a model response without storing credentials."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "model_name": model_name,
        "model_date": model_date,
        "temperature": 0,
        "response": response,
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


class LLMOnlyBaseline:
    """Ask the configured language model to solve without SolveX assistance."""

    def __init__(self, cache_dir: Path = CACHE_DIRECTORY) -> None:
        """Create an LLM-only baseline with a disk response cache."""
        self._cache_dir = cache_dir

    def run(self, problem_text: str) -> BaselineResult:
        """Request strict JSON steps and independently validate each transition."""
        started_at = perf_counter()
        try:
            client: LLMClient | None = create_client_from_env(temperature=0)
        except LLMConfigurationError as error:
            return BaselineResult(
                final_answer=None,
                steps=[],
                seconds=perf_counter() - started_at,
                status="skipped",
                message=f"SKIPPED: LLM configuration error: {error}",
                skipped=True,
            )
        if client is None:
            return BaselineResult(
                final_answer=None,
                steps=[],
                seconds=perf_counter() - started_at,
                status="skipped",
                message="SKIPPED: LLM_API_KEY is not configured.",
                skipped=True,
            )
        if not isinstance(client, GeminiLLMClient):
            return BaselineResult(
                final_answer=None,
                steps=[],
                seconds=perf_counter() - started_at,
                status="skipped",
                message="SKIPPED: configured provider does not expose model metadata.",
                skipped=True,
            )

        model_name = client.model_name
        prompt = (
            "Solve the following equation. Return only a JSON object with exactly "
            'the keys "steps" and "answer". The "steps" value must be an array '
            "of numbered strings in order, each formatted as "
            '"1. before equation -> after equation". The "answer" value must be a '
            "string containing your final answer. Do not include markdown fences "
            "or text outside the JSON object.\n"
            f"Equation: {problem_text}"
        )
        path = _cache_path(self._cache_dir, prompt, model_name)
        cached = _read_cache(path, model_name)
        if cached is None:
            try:
                response_text = client.complete(prompt)
            except LLMError as error:
                return BaselineResult(
                    final_answer=None,
                    steps=[],
                    seconds=perf_counter() - started_at,
                    status="error",
                    message=f"LLM request failed: {error}",
                    model_name=model_name,
                )
            model_date = date.today().isoformat()
            _write_cache(path, response_text, model_name, model_date)
        else:
            response_text, model_date = cached

        payload = _extract_json_object(response_text)
        if payload is None:
            invalid_steps = [(problem_text, response_text)]
            return BaselineResult(
                final_answer=None,
                steps=invalid_steps,
                seconds=perf_counter() - started_at,
                status="invalid_output",
                step_validity=[False],
                message="LLM response did not contain a valid JSON object.",
                model_name=model_name,
                model_date=model_date,
                unverified_outputs_shown=1,
            )

        raw_steps = payload.get("steps")
        answer = payload.get("answer")
        if not isinstance(raw_steps, list) or not isinstance(answer, str):
            return BaselineResult(
                final_answer=answer.strip() if isinstance(answer, str) else None,
                steps=[(problem_text, json.dumps(raw_steps))],
                seconds=perf_counter() - started_at,
                status="invalid_output",
                step_validity=[False],
                message='LLM JSON must contain a "steps" array and string "answer".',
                model_name=model_name,
                model_date=model_date,
                unverified_outputs_shown=1,
            )

        steps, validity = _parse_llm_steps(problem_text, raw_steps)
        final_answer, status = _normalize_llm_answer(answer)
        return BaselineResult(
            final_answer=final_answer,
            steps=steps,
            seconds=perf_counter() - started_at,
            status=status,
            step_validity=validity,
            message=(
                f"{sum(validity)} of {len(validity)} LLM steps passed check_step."
            ),
            model_name=model_name,
            model_date=model_date,
            unverified_outputs_shown=len(steps) + int(final_answer is not None),
        )
