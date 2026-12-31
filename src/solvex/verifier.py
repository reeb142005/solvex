"""Independently verify algebra transformations and solver results."""

from dataclasses import dataclass, field

import sympy

from solvex.search import SearchResult
from solvex.state import EquationState, Status, classify


@dataclass(frozen=True)
class StepCheck:
    """Report whether an equation transformation preserves its solution set."""

    ok: bool
    reason: str


@dataclass(frozen=True)
class VerificationReport:
    """Summarize step-by-step and final-result verification."""

    ok: bool
    per_step: list[StepCheck]
    final_ok: bool
    messages: list[str] = field(default_factory=list)


def _real_solutions(state: EquationState) -> sympy.Set:
    """Return the proposed exact roots, or solve an ordinary equation."""
    if state.solutions is not None:
        return sympy.FiniteSet(*state.solutions)
    return sympy.solveset(
        state.lhs - state.rhs,
        state.var,
        domain=sympy.S.Reals,
    )


def _common_variable_scale(
    before: EquationState, after: EquationState
) -> sympy.Expr | None:
    """Find a common variable-dependent multiplicative change to both sides."""
    ratios = []
    for before_side, after_side in (
        (before.lhs, after.lhs),
        (before.rhs, after.rhs),
    ):
        if before_side == 0:
            if after_side != 0:
                return None
            continue
        ratios.append(sympy.cancel(after_side / before_side))

    if not ratios or any(ratio != ratios[0] for ratio in ratios[1:]):
        return None
    if ratios[0].has(before.var):
        return ratios[0]
    return None


def check_step(before: EquationState, after: EquationState) -> StepCheck:
    """Check that a transformation preserves exactly the real solutions."""
    before_solutions = _real_solutions(before)
    after_solutions = _real_solutions(after)
    variable_scale = _common_variable_scale(before, after)

    if before_solutions == after_solutions:
        if variable_scale is not None:
            return StepCheck(
                False,
                "The solution sets are identical, but the step is not fine: "
                "both sides were scaled by an expression containing the variable.",
            )
        return StepCheck(True, "The step was fine: the real solution sets are identical.")

    lost_solutions = before_solutions - after_solutions
    added_solutions = after_solutions - before_solutions
    if lost_solutions != sympy.S.EmptySet and added_solutions != sympy.S.EmptySet:
        reason = (
            f"The step both lost solutions ({lost_solutions}) and added "
            f"solutions ({added_solutions})."
        )
    elif lost_solutions != sympy.S.EmptySet:
        reason = f"The step lost solutions: {lost_solutions}."
    else:
        reason = f"The step added solutions: {added_solutions}."

    if variable_scale is not None:
        reason += (
            " It also scaled both sides by an expression containing the variable."
        )
    return StepCheck(False, reason)


def check_solution(original: EquationState, value: sympy.Expr | int) -> bool:
    """Check an exact candidate by substitution into the original equation."""
    candidate = sympy.sympify(value)
    if candidate.has(sympy.Float):
        return False
    return sympy.simplify(
        original.lhs.subs(original.var, candidate)
        - original.rhs.subs(original.var, candidate)
    ) == 0


def _solution_value(state: EquationState) -> sympy.Expr | None:
    """Extract the value from either orientation of a solved equation."""
    if state.lhs == state.var and state.rhs.is_number is True:
        return state.rhs
    if state.rhs == state.var and state.lhs.is_number is True:
        return state.lhs
    return None


def verify_result(
    original: EquationState, result: SearchResult
) -> VerificationReport:
    """Verify every path step and independently confirm the reported outcome."""
    messages = []
    per_step = []
    expected_before = original

    for index, step in enumerate(result.path, start=1):
        step_check = check_step(step.before, step.after)
        if step.before != expected_before:
            step_check = StepCheck(
                False,
                f"{step_check.reason} Step {index} does not continue from the "
                "previous state.",
            )
        per_step.append(step_check)
        if not step_check.ok:
            messages.append(f"Step {index}: {step_check.reason}")
        expected_before = step.after

    final_state = result.path[-1].after if result.path else original
    final_ok = False

    if result.status is Status.SOLVED:
        value = _solution_value(final_state)
        if final_state.solutions is not None:
            proposed = _real_solutions(final_state)
            actual = _real_solutions(original)
            if proposed == actual and all(
                check_solution(original, root) for root in final_state.solutions
            ):
                final_ok = True
            else:
                lost_solutions = actual - proposed
                added_solutions = proposed - actual
                messages.append(
                    "The final quadratic root set does not match the original "
                    f"equation (lost: {lost_solutions}; added: {added_solutions})."
                )
        elif value is None:
            messages.append(
                "The result says SOLVED but its final state is not "
                f"{original.var} = value."
            )
        elif classify(final_state) is not Status.SOLVED:
            messages.append("The final state is not classified as a solved equation.")
        elif check_solution(original, value):
            final_ok = True
        else:
            messages.append(
                f"The reported value {value} does not satisfy the original equation."
            )
    elif result.status is Status.NO_SOLUTION:
        if classify(final_state) is not Status.NO_SOLUTION:
            messages.append("The final state does not establish that there is no solution.")
        elif (
            final_state.solutions == ()
            and _real_solutions(original) == sympy.S.EmptySet
        ) or (
            final_state.solutions is None
            and _real_solutions(original) == sympy.S.EmptySet
        ):
            final_ok = True
        else:
            messages.append(
                "The original equation has real solutions, or the final quadratic "
                "root set did not establish that it has none."
            )
    elif result.status is Status.INFINITE:
        if classify(final_state) is not Status.INFINITE:
            messages.append(
                "The final state does not establish infinitely many solutions."
            )
        elif _real_solutions(original) == sympy.S.Reals:
            final_ok = True
        else:
            messages.append(
                "The original equation does not have all real numbers as solutions."
            )
    else:
        messages.append("The search result is UNSOLVED and has no verified final answer.")

    if not final_ok and not any(
        message.startswith("The result says")
        or message.startswith("The final quadratic root set")
        for message in messages
    ):
        if result.status in (Status.SOLVED, Status.NO_SOLUTION, Status.INFINITE):
            messages.append(f"The reported status {result.status.name} was not verified.")

    return VerificationReport(
        ok=all(step_check.ok for step_check in per_step) and final_ok,
        per_step=per_step,
        final_ok=final_ok,
        messages=messages,
    )
