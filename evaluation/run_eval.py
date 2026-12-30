"""Run all configured solvers and report CSV-derived evaluation metrics."""

from __future__ import annotations

import argparse
import csv
import json
import platform
import re
import sys
from collections import defaultdict
from datetime import date
from fractions import Fraction
from pathlib import Path
from typing import Any, Protocol

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from evaluation.baselines import (
    AStarBaseline,
    BFSBaseline,
    BaselineResult,
    FixedOrderBaseline,
    LLMOnlyBaseline,
)

DEFAULT_DATASET = Path(__file__).resolve().parents[1] / "data" / "problems.json"
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent / "results"
SOLVER_ORDER = ("astar", "bfs", "fixed_order", "llm_only")
DIFFICULTY_ORDER = ("easy", "medium", "hard", "quadratic", "special")
CSV_FIELDS = (
    "evaluation_date",
    "python_version",
    "seed",
    "llm_model_name",
    "llm_response_date",
    "problem_id",
    "difficulty",
    "text",
    "expected",
    "expected_status",
    "solver",
    "final_answer",
    "status",
    "answer_correct",
    "skipped",
    "step_count",
    "valid_steps",
    "total_steps",
    "step_validity_rate",
    "steps_json",
    "nodes_expanded",
    "seconds",
    "elapsed_ms",
    "unverified_outputs_shown",
    "message",
)


class _Baseline(Protocol):
    """Define the common solver interface used by the runner."""

    def run(self, problem_text: str) -> BaselineResult:
        """Return one benchmark result for a problem."""


def _read_dataset(path: Path) -> tuple[int, list[dict[str, Any]]]:
    """Load a problem dataset and validate its minimal header and row shape."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("seed"), int):
        raise ValueError("Dataset must contain an integer seed in its header.")
    problems = data.get("problems")
    if not isinstance(problems, list) or not all(
        isinstance(problem, dict) for problem in problems
    ):
        raise ValueError("Dataset must contain a problems array of objects.")
    required = {"id", "difficulty", "text", "expected", "expected_status"}
    for problem in problems:
        if not required.issubset(problem):
            raise ValueError("Each problem must include id, difficulty, text, expected, and expected_status.")
    return data["seed"], problems


def _select_problems(
    problems: list[dict[str, Any]], quick: bool
) -> list[dict[str, Any]]:
    """Select all problems, or three deterministic samples from five tiers."""
    if not quick:
        return problems

    selected = []
    for difficulty in ("easy", "medium", "hard", "quadratic", "special"):
        tier = [problem for problem in problems if problem["difficulty"] == difficulty]
        if len(tier) < 3:
            raise ValueError(
                f"Quick evaluation requires at least three {difficulty} problems."
            )
        selected.extend(tier[:3])
    return selected


def _answer_is_correct(
    problem: dict[str, Any], result: BaselineResult
) -> bool | None:
    """Compare a baseline's exact answer or status to the dataset expectation."""
    if result.skipped:
        return None
    expected_status = problem["expected_status"]
    if expected_status == "solved":
        expected = problem["expected"]
        if isinstance(expected, list):
            if result.status != "solved" or result.final_answer is None:
                return False
            answer = result.final_answer.strip()
            if answer.startswith("{") and answer.endswith("}"):
                answer = answer[1:-1]
            answer = re.sub(r"\bx\s*=", "", answer, flags=re.IGNORECASE)
            answer_parts = re.split(r",|\bor\b", answer, flags=re.IGNORECASE)
            try:
                actual_roots = {Fraction(part.strip()) for part in answer_parts}
                expected_roots = {Fraction(value) for value in expected}
            except (ValueError, ZeroDivisionError):
                return False
            return actual_roots == expected_roots
        return (
            result.status == "solved"
            and result.final_answer == expected
        )
    return result.status == expected_status


def _row_for_result(
    problem: dict[str, Any],
    solver: str,
    result: BaselineResult,
    evaluation_date: str,
    python_version: str,
    seed: int,
    llm_model_name: str,
) -> dict[str, Any]:
    """Flatten one problem/solver result into a CSV row."""
    valid_steps = sum(result.step_validity)
    total_steps = len(result.step_validity)
    step_rate = valid_steps / total_steps if total_steps else ""
    answer_correct = _answer_is_correct(problem, result)
    return {
        "evaluation_date": evaluation_date,
        "python_version": python_version,
        "seed": seed,
        "llm_model_name": llm_model_name,
        "llm_response_date": result.model_date or "",
        "problem_id": problem["id"],
        "difficulty": problem["difficulty"],
        "text": problem["text"],
        "expected": (
            json.dumps(problem["expected"], ensure_ascii=True)
            if isinstance(problem["expected"], list)
            else problem["expected"] if problem["expected"] is not None else ""
        ),
        "expected_status": problem["expected_status"],
        "solver": solver,
        "final_answer": result.final_answer or "",
        "status": result.status,
        "answer_correct": "" if answer_correct is None else int(answer_correct),
        "skipped": int(result.skipped),
        "step_count": len(result.steps),
        "valid_steps": valid_steps,
        "total_steps": total_steps,
        "step_validity_rate": step_rate,
        "steps_json": json.dumps(result.steps, ensure_ascii=True),
        "nodes_expanded": (
            "" if result.nodes_expanded is None else result.nodes_expanded
        ),
        "seconds": result.seconds,
        "elapsed_ms": result.seconds * 1000,
        "unverified_outputs_shown": result.unverified_outputs_shown,
        "message": result.message or "",
    }


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    """Write all per-problem and per-solver results to a stable CSV schema."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def _read_csv(path: Path) -> list[dict[str, str]]:
    """Read evaluation rows from the CSV source of truth."""
    with path.open("r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def _group_rows(
    rows: list[dict[str, str]],
) -> dict[tuple[str, str], list[dict[str, str]]]:
    """Group CSV rows by solver and difficulty."""
    groups: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        groups[(row["solver"], row["difficulty"])].append(row)
    return groups


def _format_accuracy(rows: list[dict[str, str]]) -> str:
    """Compute answer accuracy from non-skipped CSV records."""
    scored = [row for row in rows if row["answer_correct"] != ""]
    if not scored:
        return "n/a"
    correct = sum(int(row["answer_correct"]) for row in scored)
    return f"{correct}/{len(scored)} ({correct / len(scored):.1%})"


def _format_step_rate(rows: list[dict[str, str]]) -> str:
    """Compute weighted transition validity from CSV counts."""
    total = sum(int(row["total_steps"]) for row in rows)
    if total == 0:
        return "n/a"
    valid = sum(int(row["valid_steps"]) for row in rows)
    return f"{valid}/{total} ({valid / total:.1%})"


def _format_average(
    rows: list[dict[str, str]], field: str, multiplier: float = 1.0
) -> str:
    """Compute a mean over non-skipped rows with a populated metric."""
    values = [
        float(row[field]) * multiplier
        for row in rows
        if row["skipped"] != "1" and row[field] != ""
    ]
    return f"{sum(values) / len(values):.2f}" if values else "n/a"


def write_summary_from_csv(csv_path: Path, summary_path: Path) -> None:
    """Generate all summary text and metadata exclusively from the CSV."""
    rows = _read_csv(csv_path)
    if not rows:
        raise ValueError("Cannot create a summary from an empty results CSV.")
    groups = _group_rows(rows)
    metadata_fields = (
        ("evaluation_date", "Evaluation date"),
        ("python_version", "Python version"),
        ("seed", "Dataset seed"),
        ("llm_model_name", "LLM model name"),
        ("llm_response_date", "LLM response date"),
    )
    metadata_lines = []
    for field, label in metadata_fields:
        values = sorted({row[field] for row in rows if row[field]})
        value = ", ".join(values) if values else "not recorded"
        metadata_lines.append(f"- **{label}:** {value}")

    lines = [
        "# SolveX evaluation summary",
        "",
        *metadata_lines,
        "",
        "| Solver | Difficulty | Final-answer accuracy | Step validity rate | Average steps | Nodes expanded (avg) | Average time (ms) | Unverified outputs shown |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for solver in SOLVER_ORDER:
        for difficulty in DIFFICULTY_ORDER:
            grouped = groups.get((solver, difficulty))
            if not grouped:
                continue
            nodes = _format_average(grouped, "nodes_expanded")
            lines.append(
                "| "
                + " | ".join(
                    (
                        solver,
                        difficulty,
                        _format_accuracy(grouped),
                        _format_step_rate(grouped),
                        _format_average(grouped, "step_count"),
                        nodes,
                        _format_average(grouped, "elapsed_ms"),
                        str(
                            sum(
                                int(row["unverified_outputs_shown"])
                                for row in grouped
                            )
                        ),
                    )
                )
                + " |"
            )
    lines.append("")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text("\n".join(lines), encoding="utf-8")


def _chart_accuracy(rows: list[dict[str, str]], output_dir: Path) -> None:
    """Plot final-answer accuracy by difficulty for each solver from CSV data."""
    groups = _group_rows(rows)
    difficulties = [name for name in DIFFICULTY_ORDER if any(
        row["difficulty"] == name for row in rows
    )]
    solvers = [name for name in SOLVER_ORDER if any(
        row["solver"] == name for row in rows
    )]
    width = 0.8 / max(len(solvers), 1)
    positions = list(range(len(difficulties)))
    figure, axis = plt.subplots(figsize=(9, 5))
    for solver_index, solver in enumerate(solvers):
        values = []
        for difficulty in difficulties:
            metric = _format_accuracy(groups.get((solver, difficulty), []))
            if metric == "n/a":
                values.append(float("nan"))
            else:
                correct, fraction = metric.split(" ", maxsplit=1)
                values.append(float(fraction.strip("()%")) / 100)
        offsets = [
            position - 0.4 + width * (solver_index + 0.5)
            for position in positions
        ]
        axis.bar(offsets, values, width=width, label=solver)
    axis.set_xticks(positions, difficulties)
    axis.set_ylim(0, 1)
    axis.set_ylabel("Final-answer accuracy")
    axis.set_title("Accuracy by difficulty and solver")
    axis.legend()
    figure.tight_layout()
    figure.savefig(output_dir / "accuracy_by_difficulty.png")
    plt.close(figure)


def _chart_nodes_expanded(rows: list[dict[str, str]], output_dir: Path) -> None:
    """Plot mean expanded nodes for A* and BFS by difficulty from CSV data."""
    difficulties = [name for name in DIFFICULTY_ORDER if any(
        row["difficulty"] == name and row["solver"] in ("astar", "bfs")
        for row in rows
    )]
    positions = list(range(len(difficulties)))
    width = 0.36
    figure, axis = plt.subplots(figsize=(8, 5))
    for solver_index, solver in enumerate(("astar", "bfs")):
        values = []
        for difficulty in difficulties:
            selected = [
                float(row["nodes_expanded"])
                for row in rows
                if row["solver"] == solver
                and row["difficulty"] == difficulty
                and row["nodes_expanded"] != ""
            ]
            values.append(sum(selected) / len(selected) if selected else float("nan"))
        offsets = [
            position + (solver_index - 0.5) * width for position in positions
        ]
        axis.bar(offsets, values, width=width, label=solver)
    axis.set_xticks(positions, difficulties)
    axis.set_ylabel("Mean nodes expanded")
    axis.set_title("Search effort: A* vs BFS")
    axis.legend()
    figure.tight_layout()
    figure.savefig(output_dir / "nodes_expanded_astar_vs_bfs.png")
    plt.close(figure)


def _chart_step_validity(rows: list[dict[str, str]], output_dir: Path) -> None:
    """Plot weighted step validity by solver using only CSV step counts."""
    solvers = [name for name in SOLVER_ORDER if any(
        row["solver"] == name for row in rows
    )]
    values = []
    for solver in solvers:
        selected = [row for row in rows if row["solver"] == solver]
        total = sum(int(row["total_steps"]) for row in selected)
        valid = sum(int(row["valid_steps"]) for row in selected)
        values.append(valid / total if total else float("nan"))
    figure, axis = plt.subplots(figsize=(8, 5))
    axis.bar(solvers, values)
    axis.set_ylim(0, 1)
    axis.set_ylabel("Step validity rate")
    axis.set_title("Step validity by solver")
    figure.tight_layout()
    figure.savefig(output_dir / "step_validity_by_solver.png")
    plt.close(figure)


def create_charts_from_csv(csv_path: Path, output_dir: Path) -> None:
    """Create all evaluation charts from the persisted CSV results."""
    rows = _read_csv(csv_path)
    if not rows:
        raise ValueError("Cannot create charts from an empty results CSV.")
    output_dir.mkdir(parents=True, exist_ok=True)
    _chart_accuracy(rows, output_dir)
    _chart_nodes_expanded(rows, output_dir)
    _chart_step_validity(rows, output_dir)


def run_evaluation(
    quick: bool = False,
    dataset_path: Path = DEFAULT_DATASET,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
) -> Path:
    """Run each baseline on the dataset and generate CSV-derived reports."""
    seed, problems = _read_dataset(dataset_path)
    selected = _select_problems(problems, quick)
    if not selected:
        raise ValueError("The evaluation dataset contains no problems.")

    solvers: tuple[tuple[str, _Baseline], ...] = (
        ("astar", AStarBaseline()),
        ("bfs", BFSBaseline()),
        ("fixed_order", FixedOrderBaseline()),
        ("llm_only", LLMOnlyBaseline()),
    )
    evaluation_date = date.today().isoformat()
    python_version = platform.python_version()
    measured_results: list[tuple[dict[str, Any], str, BaselineResult]] = []
    model_names = set()
    for problem in selected:
        for solver_name, solver in solvers:
            result = solver.run(problem["text"])
            measured_results.append((problem, solver_name, result))
            if solver_name == "llm_only" and result.model_name:
                model_names.add(result.model_name)
    llm_model_name = ", ".join(sorted(model_names)) if model_names else "not configured"

    rows = [
        _row_for_result(
            problem,
            solver_name,
            result,
            evaluation_date,
            python_version,
            seed,
            llm_model_name,
        )
        for problem, solver_name, result in measured_results
    ]
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "results.csv"
    _write_csv(csv_path, rows)
    write_summary_from_csv(csv_path, output_dir / "summary.md")
    create_charts_from_csv(csv_path, output_dir)
    return csv_path


def main(argv: list[str] | None = None) -> int:
    """Run the full or quick evaluation from the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args(argv)
    try:
        csv_path = run_evaluation(
            quick=args.quick,
            dataset_path=args.data,
            output_dir=args.output_dir,
        )
    except (OSError, UnicodeError, ValueError, KeyError) as error:
        print(f"Evaluation failed: {error}", file=sys.stderr)
        return 1
    print(f"Wrote evaluation results to {csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
