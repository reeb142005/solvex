"""Tests for exact, backwards-generated equation evaluation data."""

import ast
import json
import operator
from string import ascii_lowercase
from collections import Counter
from fractions import Fraction
from pathlib import Path

import pytest

from evaluation.generate_problems import generate_problems, write_problems
from solvex.parser import (
    ParseError,
    is_linear,
    is_supported_equation,
    parse_equation,
)
from solvex.state import Status, classify

DATASET_PATH = Path(__file__).resolve().parents[1] / "data" / "problems.json"
_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}


def _evaluate_exact(node: ast.AST, solution: Fraction) -> Fraction:
    """Evaluate generated arithmetic using only exact Fraction operations."""
    if isinstance(node, ast.Constant) and isinstance(node.value, int):
        return Fraction(node.value)
    if isinstance(node, ast.Name) and node.id in ascii_lowercase:
        return solution
    if isinstance(node, ast.UnaryOp):
        value = _evaluate_exact(node.operand, solution)
        if isinstance(node.op, ast.USub):
            return -value
        if isinstance(node.op, ast.UAdd):
            return value
    if isinstance(node, ast.BinOp):
        operation = _BINARY_OPERATORS.get(type(node.op))
        if operation is not None:
            return operation(
                _evaluate_exact(node.left, solution),
                _evaluate_exact(node.right, solution),
            )
    raise AssertionError(f"Unsupported generated expression: {ast.dump(node)}")


def test_checked_in_dataset_has_required_counts_and_expected_answers() -> None:
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    problems = dataset["problems"]

    assert dataset["seed"] == 42
    assert dataset["generator_version"]
    assert len(problems) == 116
    assert Counter(problem["difficulty"] for problem in problems) == {
        "easy": 30,
        "medium": 30,
        "hard": 30,
        "quadratic": 20,
        "special": 6,
    }
    assert Counter(
        problem["expected_status"]
        for problem in problems
        if problem["difficulty"] == "special"
    ) == {"no_solution": 2, "infinite": 2, "invalid": 2}
    assert len({problem["id"] for problem in problems}) == len(problems)

    for problem in problems:
        if problem["expected"] is None:
            assert problem["expected_status"] in {
                "no_solution",
                "infinite",
                "invalid",
            }
            if problem["expected_status"] == "invalid":
                with pytest.raises(ParseError):
                    parse_equation(problem["text"])
            else:
                state = parse_equation(problem["text"])
                expected_status = (
                    Status.NO_SOLUTION
                    if problem["expected_status"] == "no_solution"
                    else Status.INFINITE
                )
                assert classify(state) is expected_status
            continue
        if problem["difficulty"] == "quadratic":
            expected_roots = [Fraction(value) for value in problem["expected"]]
            assert expected_roots
            for solution in expected_roots:
                lhs_text, rhs_text = problem["text"].split("=")
                lhs = _evaluate_exact(
                    ast.parse(lhs_text.strip().replace("^", "**"), mode="eval").body,
                    solution,
                )
                rhs = _evaluate_exact(
                    ast.parse(rhs_text.strip().replace("^", "**"), mode="eval").body,
                    solution,
                )
                assert lhs == rhs, (problem["text"], solution)
            state = parse_equation(problem["text"])
            assert is_supported_equation(state)
            assert not is_linear(state)
            continue

        solution = Fraction(problem["expected"])
        lhs_text, rhs_text = problem["text"].split("=")
        lhs = _evaluate_exact(
            ast.parse(lhs_text.strip().replace("^", "**"), mode="eval").body,
            solution,
        )
        rhs = _evaluate_exact(
            ast.parse(rhs_text.strip().replace("^", "**"), mode="eval").body,
            solution,
        )
        assert lhs == rhs, problem["text"]
        assert is_linear(parse_equation(problem["text"]))

    hard_problems = [
        problem for problem in problems if problem["difficulty"] == "hard"
    ]
    medium_problems = [
        problem for problem in problems if problem["difficulty"] == "medium"
    ]
    assert all("(" in problem["text"] for problem in hard_problems)
    assert all("/" in problem["text"] for problem in hard_problems)
    assert all(
        str(parse_equation(problem["text"]).var)
        in problem["text"].split("=")[1]
        for problem in hard_problems
    )
    assert all("-" in problem["text"] or "/" in problem["text"] for problem in medium_problems)
    variables = {
        str(parse_equation(problem["text"]).var)
        for problem in problems
        if problem["expected_status"] != "invalid"
    }
    assert len(variables) > 1


def test_generation_is_reproducible_and_writes_header(tmp_path: Path) -> None:
    first = generate_problems(seed=7)
    second = generate_problems(seed=7)
    output = write_problems(tmp_path / "nested" / "problems.json", seed=7)

    assert first == second
    assert json.loads(output.read_text(encoding="utf-8")) == first
    assert first["seed"] == 7
    assert first["generator_version"]
