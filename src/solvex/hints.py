"""Generate progressively detailed hints from verified solution paths."""

from dataclasses import dataclass

import sympy

from solvex.rules import RULES
from solvex.search import SearchResult, solve
from solvex.state import EquationState, Status, classify
from solvex.verifier import verify_result


@dataclass(frozen=True)
class Hint:
    """Contain a clamped hint level, its text, and optional next-rule name."""

    level: int
    text: str
    rule_name: str | None


class HintVerificationError(RuntimeError):
    """Raised when neither search result can be verified for hint generation."""


def _hint_goal(rule_name: str, explanation: str, variable: sympy.Symbol) -> str:
    """Describe the goal of the next move without naming its rule."""
    if rule_name == "distribute_brackets":
        return "Expand the brackets."
    if rule_name == "combine_like_terms":
        return "Combine like terms on each side."
    if rule_name == "clear_fractions":
        return "Get rid of the fractions."
    if rule_name == "move_term":
        if "to the right" in explanation:
            return "Try to get the constants on the other side."
        return f"Try to get all the {variable} terms on one side."
    if rule_name == "divide_by_coefficient":
        return f"Get {variable} by itself."
    if rule_name == "swap_sides":
        return f"Put the side containing {variable} on the left."
    if rule_name == "move_all_terms_left":
        return "Rewrite the quadratic with zero on the right."
    if rule_name == "factor_quadratic":
        return "Look for two factors whose product gives the quadratic."
    if rule_name == "zero_product_property":
        return "Set each factor equal to zero to find every root."
    if rule_name == "quadratic_discriminant":
        return "Find the discriminant to learn how many real roots there are."
    if rule_name == "quadratic_formula":
        return "Use the quadratic formula to find all real roots."
    return "Think about the next equivalent transformation."


def _search_and_verify(state: EquationState) -> SearchResult:
    """Find a solution with A*, retry with BFS if verification fails."""
    result = solve(state, strategy="astar")
    if verify_result(state, result).ok:
        return result

    result = solve(state, strategy="bfs")
    if verify_result(state, result).ok:
        return result

    raise HintVerificationError(
        "I could not verify a solution, so I will not show an unverified hint."
    )


def _format_complete_solution(result: SearchResult) -> str:
    """Format every verified step and its final equation."""
    lines = []
    for index, step in enumerate(result.path, start=1):
        lines.append(
            f"{index}. {step.before.pretty()} -> {step.after.pretty()}\n"
            f"   {step.explanation}\n"
            f"   Why: {step.justification}"
        )
    final_state = result.path[-1].after
    if result.status is Status.SOLVED:
        if final_state.solutions is not None:
            roots = ", ".join(str(root) for root in final_state.solutions)
            if len(final_state.solutions) == 1:
                lines.append(f"Solution: {final_state.var} = {roots}")
            else:
                lines.append(f"Solutions: {final_state.var} = {{{roots}}}")
            return "\n".join(lines)
        value = (
            final_state.rhs
            if final_state.lhs == final_state.var
            else final_state.lhs
        )
        lines.append(f"Solution: {final_state.var} = {value}")
    elif result.status is Status.NO_SOLUTION:
        lines.append("This equation has no solution.")
    elif result.status is Status.INFINITE:
        lines.append("Every real number is a solution.")
    return "\n".join(lines)


def get_hint(state: EquationState, level: int) -> Hint:
    """Return a progressively detailed hint without showing unverified steps."""
    clamped_level = max(1, min(4, level))
    initial_status = classify(state)
    if initial_status is Status.SOLVED:
        return Hint(clamped_level, "This equation is already solved.", None)
    if initial_status is Status.NO_SOLUTION:
        return Hint(clamped_level, "This equation has no solution.", None)
    if initial_status is Status.INFINITE:
        return Hint(clamped_level, "Every real number is a solution.", None)

    result = _search_and_verify(state)
    if result.status is Status.NO_SOLUTION:
        return Hint(clamped_level, "This equation has no solution.", None)
    if result.status is Status.INFINITE:
        return Hint(clamped_level, "Every real number is a solution.", None)
    if result.status is not Status.SOLVED or not result.path:
        raise HintVerificationError(
            "I could not find a verified next step for this equation."
        )

    next_step = result.path[0]
    rule = next(rule for rule in RULES if rule.name == next_step.rule_name)
    if clamped_level == 1:
        return Hint(
            clamped_level,
            _hint_goal(
                next_step.rule_name,
                next_step.explanation,
                state.var,
            ),
            None,
        )
    if clamped_level == 2:
        return Hint(
            clamped_level,
            f"Next rule: {rule.name}. {rule.justification}",
            rule.name,
        )
    if clamped_level == 3:
        text = (
            f"{next_step.before.pretty()} -> {next_step.after.pretty()}\n"
            f"{next_step.explanation}\nWhy: {next_step.justification}"
        )
        return Hint(clamped_level, text, rule.name)
    return Hint(clamped_level, _format_complete_solution(result), rule.name)
