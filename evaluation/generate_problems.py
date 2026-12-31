"""Generate a deterministic, exact-rational SolveX evaluation dataset."""

from __future__ import annotations

import argparse
import json
import random
from fractions import Fraction
from math import lcm
from pathlib import Path

GENERATOR_VERSION = "1.2"
DEFAULT_SEED = 42
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "data" / "problems.json"


def _format_fraction(value: Fraction) -> str:
    """Render a Fraction without decimal approximation."""
    if value.denominator == 1:
        return str(value.numerator)
    return f"{value.numerator}/{value.denominator}"


def _signed_constant(value: Fraction) -> str:
    """Render a nonzero addend with its arithmetic sign."""
    sign = "+" if value > 0 else "-"
    return f"{sign} {_format_fraction(abs(value))}"


def _solution(rng: random.Random) -> Fraction:
    """Choose a small integer or simple exact fraction."""
    numerator = rng.randint(-8, 8)
    denominator = rng.choice((1, 1, 1, 2, 3, 4))
    return Fraction(numerator, denominator)


def _variable(rng: random.Random, index: int) -> str:
    """Use x for most problems and a varied lowercase letter for a share."""
    if index % 3 != 0:
        return "x"
    return rng.choice(("y", "z", "a", "t", "m"))


def _make_easy_problem(rng: random.Random, index: int) -> dict[str, object]:
    """Build a one-step equation backwards from its known solution."""
    solution = Fraction(rng.randint(-12, 12))
    variable = _variable(rng, index)
    if rng.choice(("add", "multiply")) == "add":
        shift = Fraction(rng.choice(tuple(range(-10, 0)) + tuple(range(1, 11))))
        text = (
            f"{variable} {_signed_constant(shift)} = "
            f"{_format_fraction(solution + shift)}"
        )
    else:
        coefficient = Fraction(rng.randint(2, 9))
        if rng.choice((True, False)):
            coefficient = -coefficient
        text = (
            f"{_format_fraction(coefficient)}*{variable} = "
            f"{_format_fraction(coefficient * solution)}"
        )
    return {
        "id": f"easy-{index:03d}",
        "difficulty": "easy",
        "text": text,
        "expected": _format_fraction(solution),
        "expected_status": "solved",
    }


def _make_medium_problem(rng: random.Random, index: int) -> dict[str, object]:
    """Build a two-step equation with a negative or fractional constant."""
    solution = _solution(rng)
    variable = _variable(rng, index)
    coefficient = Fraction(rng.choice((-5, -4, -3, -2, 2, 3, 4, 5)))
    constant = rng.choice(
        (
            Fraction(-7),
            Fraction(-5),
            Fraction(1, 2),
            Fraction(-2, 3),
            Fraction(3, 4),
            Fraction(-5, 2),
        )
    )
    result = coefficient * solution + constant
    text = (
        f"{_format_fraction(coefficient)}*{variable} {_signed_constant(constant)} "
        f"= {_format_fraction(result)}"
    )
    return {
        "id": f"medium-{index:03d}",
        "difficulty": "medium",
        "text": text,
        "expected": _format_fraction(solution),
        "expected_status": "solved",
    }


def _make_hard_problem(rng: random.Random, index: int) -> dict[str, object]:
    """Build a bracketed, fractional equation with variables on both sides."""
    solution = _solution(rng)
    variable = _variable(rng, index)
    denominator = rng.choice((2, 3, 4, 5))
    numerator = rng.choice((-7, -6, -5, -4, -3, -2, 2, 3, 4, 5, 6, 7))
    while Fraction(numerator, denominator).denominator == 1:
        denominator = rng.choice((2, 3, 4, 5))
    coefficient = Fraction(numerator, denominator)
    bracket_constant = Fraction(rng.choice((-5, -3, -2, 1, 2, 4, 5)))
    outside_constant = rng.choice(
        (Fraction(-3, 2), Fraction(-1), Fraction(1, 3), Fraction(2), Fraction(5, 2))
    )
    right_coefficient = Fraction(rng.choice((-4, -3, -2, 2, 3, 4)))
    while right_coefficient == coefficient:
        right_coefficient = Fraction(rng.choice((-4, -3, -2, 2, 3, 4)))
    right_constant = (
        coefficient * (solution + bracket_constant)
        + outside_constant
        - right_coefficient * solution
    )

    text = (
        f"({numerator}*({variable} {_signed_constant(bracket_constant)}))/"
        f"{denominator} "
        f"{_signed_constant(outside_constant)} = "
        f"{_format_fraction(right_coefficient)}*{variable}"
        f"{' ' + _signed_constant(right_constant) if right_constant else ''}"
    )
    return {
        "id": f"hard-{index:03d}",
        "difficulty": "hard",
        "text": text,
        "expected": _format_fraction(solution),
        "expected_status": "solved",
    }


def _format_polynomial_term(coefficient: Fraction, term: str) -> str:
    """Render one signed polynomial term using exact fraction notation."""
    magnitude = abs(coefficient)
    if term and magnitude == 1:
        rendered = term
    elif term:
        rendered = f"{_format_fraction(magnitude)}*{term}"
    else:
        rendered = _format_fraction(magnitude)
    return ("-" if coefficient < 0 else "") + rendered


def _format_quadratic(
    leading: Fraction,
    linear: Fraction,
    constant: Fraction,
    variable: str,
) -> str:
    """Render a quadratic polynomial without decimal approximations."""
    terms = [
        (leading, f"{variable}^2"),
        (linear, variable),
        (constant, ""),
    ]
    rendered = ""
    for coefficient, term in terms:
        if coefficient == 0:
            continue
        value = _format_polynomial_term(coefficient, term)
        if not rendered:
            rendered = value
        elif coefficient < 0:
            rendered += f" - {value[1:]}"
        else:
            rendered += f" + {value}"
    return rendered or "0"


def _make_quadratic_problem(rng: random.Random, index: int) -> dict[str, object]:
    """Build an integer-coefficient quadratic backwards from exact real roots."""
    root_pool = tuple(
        Fraction(numerator, denominator)
        for numerator in (-3, -2, -1, 0, 1, 2, 3)
        for denominator in (1, 2, 3)
    )
    variable = _variable(rng, index)
    first_root = rng.choice(root_pool)
    if index % 5 == 0:
        second_root = first_root
    else:
        second_root = rng.choice(
            tuple(root for root in root_pool if root != first_root)
        )

    scale = lcm(first_root.denominator, second_root.denominator) ** 2
    scale *= rng.choice((1, 2, 3))
    leading = Fraction(scale)
    linear = -leading * (first_root + second_root)
    constant = leading * first_root * second_root
    text = f"{_format_quadratic(leading, linear, constant, variable)} = 0"
    expected_roots = sorted({first_root, second_root})
    return {
        "id": f"quadratic-{index:03d}",
        "difficulty": "quadratic",
        "text": text,
        "expected": [_format_fraction(root) for root in expected_roots],
        "expected_status": "solved",
    }


def _special_problems() -> list[dict[str, object]]:
    """Return fixed classification and invalid-input cases."""
    cases = (
        ("no-solution-01", "2x+1=2x+3", "no_solution"),
        ("no-solution-02", "x+4=x+2", "no_solution"),
        ("identity-01", "2x+1=2x+1", "infinite"),
        ("identity-02", "y=y", "infinite"),
        ("invalid-01", "x+ = 4", "invalid"),
        ("invalid-02", "2y+1=5=6", "invalid"),
    )
    return [
        {
            "id": f"special-{problem_id}",
            "difficulty": "special",
            "text": text,
            "expected": None,
            "expected_status": status,
        }
        for problem_id, text, status in cases
    ]


def generate_problems(seed: int = DEFAULT_SEED) -> dict[str, object]:
    """Build 90 linear equations, 20 quadratics, and six special cases."""
    rng = random.Random(seed)
    problems = [
        _make_easy_problem(rng, index) for index in range(1, 31)
    ]
    problems.extend(_make_medium_problem(rng, index) for index in range(1, 31))
    problems.extend(_make_hard_problem(rng, index) for index in range(1, 31))
    problems.extend(
        _make_quadratic_problem(rng, index) for index in range(1, 21)
    )
    problems.extend(_special_problems())
    return {
        "seed": seed,
        "generator_version": GENERATOR_VERSION,
        "problems": problems,
    }


def write_problems(
    output_path: Path = DEFAULT_OUTPUT, seed: int = DEFAULT_SEED
) -> Path:
    """Write the generated dataset as formatted UTF-8 JSON."""
    dataset = generate_problems(seed)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(dataset, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return output_path


def main(argv: list[str] | None = None) -> int:
    """Generate the default dataset or write to a selected path and seed."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    output = write_problems(args.output, args.seed)
    print(f"Wrote {len(generate_problems(args.seed)['problems'])} problems to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
