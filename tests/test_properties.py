"""Hypothesis properties for exact linear-equation solving."""

import sympy
from string import ascii_lowercase
from hypothesis import given, settings, strategies as st

from solvex.parser import parse_equation
from solvex.search import solve
from solvex.state import Status
from solvex.verifier import verify_result


@st.composite
def equation_with_known_solution(
    draw: st.DrawFn,
) -> tuple[str, sympy.Rational, str]:
    """Build a supported linear equation with one known exact solution."""
    integer_solutions = st.integers(min_value=-3, max_value=3).map(sympy.Integer)
    fractional_solutions = st.sampled_from(
        [
            sympy.Rational(-3, 2),
            sympy.Rational(-1, 2),
            sympy.Rational(1, 2),
            sympy.Rational(3, 2),
        ]
    )
    x0 = draw(st.one_of(integer_solutions, fractional_solutions))
    variable = draw(st.sampled_from(tuple(ascii_lowercase)))

    a = draw(st.integers(min_value=1, max_value=4)) * draw(st.sampled_from([-1, 1]))
    b = draw(st.integers(min_value=-4, max_value=4))
    c = draw(st.integers(min_value=-4, max_value=4))
    nonzero_difference = draw(st.integers(min_value=1, max_value=4)) * draw(
        st.sampled_from([-1, 1])
    )
    d = a + nonzero_difference
    e = sympy.Rational(a) * (x0 + b) + c - d * x0
    equation = (
        f"{a}*({variable} + ({b})) + ({c}) = "
        f"{d}*{variable} + ({sympy.sstr(e)})"
    )
    return equation, x0, variable


@settings(max_examples=100, deadline=None)
@given(equation_with_known_solution())
def test_generated_linear_equations_parse_solve_verify_and_agree(
    generated: tuple[str, sympy.Rational, str],
) -> None:
    text, x0, variable = generated
    original = parse_equation(text)
    assert original.var == sympy.Symbol(variable)

    astar_result = solve(original, "astar")
    assert astar_result.status is Status.SOLVED, text
    final_state = astar_result.path[-1].after if astar_result.path else original
    value = (
        final_state.rhs
        if final_state.lhs == original.var
        else final_state.lhs
    )
    assert value == x0, text

    report = verify_result(original, astar_result)
    assert report.ok, f"{text}: {report.messages}"

    bfs_result = solve(original, "bfs")
    assert bfs_result.status is Status.SOLVED, text
    bfs_final = bfs_result.path[-1].after if bfs_result.path else original
    bfs_value = bfs_final.rhs if bfs_final.lhs == original.var else bfs_final.lhs
    assert bfs_value == value, text


# Hypothesis shrinks integer coefficients toward zero and simpler signs/values;
# because e is recomputed from the drawn inputs, shrinking preserves x0 as a
# solution and a != d. The finite fraction choices shrink by selecting an
# earlier listed fraction rather than simplifying numerator/denominator.
# Limitations: each example runs both BFS and A*, so broad coefficient ranges
# or more complicated expressions can make this property slow. Choosing a and
# d through a nonzero difference avoids filtered/rejected degenerate a == d
# cases; the small ranges still include zero constants and equations already
# isolated at parse time, so such valid examples can produce an empty path.
