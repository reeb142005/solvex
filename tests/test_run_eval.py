"""Tests for quick evaluation output, charts, and CSV-based summaries."""

import csv
import platform
from pathlib import Path

import pytest

from evaluation.run_eval import CSV_FIELDS, main, write_summary_from_csv


def test_quick_mode_writes_results_summary_and_three_charts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)

    exit_code = main(["--quick", "--output-dir", str(tmp_path)])

    assert exit_code == 0
    results_path = tmp_path / "results.csv"
    summary_path = tmp_path / "summary.md"
    assert results_path.exists()
    assert summary_path.exists()
    with results_path.open("r", newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 60
    assert {row["solver"] for row in rows} == {
        "astar",
        "bfs",
        "fixed_order",
        "llm_only",
    }
    assert len({row["problem_id"] for row in rows}) == 15
    assert {
        row["difficulty"] for row in rows
    } == {"easy", "medium", "hard", "quadratic", "special"}
    for solver in ("astar", "bfs", "fixed_order"):
        assert all(
            row["unverified_outputs_shown"] == "0"
            for row in rows
            if row["solver"] == solver
        )
    assert all(
        row["nodes_expanded"] != ""
        for row in rows
        if row["solver"] in ("astar", "bfs")
    )
    assert all(
        row["answer_correct"] == "1"
        and row["unverified_outputs_shown"] == "0"
        for row in rows
        if row["solver"] in ("astar", "bfs", "fixed_order")
        and row["difficulty"] == "quadratic"
    )
    assert all(
        row["nodes_expanded"] == ""
        for row in rows
        if row["solver"] in ("fixed_order", "llm_only")
    )
    summary = summary_path.read_text(encoding="utf-8")
    assert "**Dataset seed:** 42" in summary
    assert f"**Python version:** {platform.python_version()}" in summary
    assert "**LLM model name:** not configured" in summary
    assert "- **Evaluation date:**" in summary

    for chart_name in (
        "accuracy_by_difficulty.png",
        "nodes_expanded_astar_vs_bfs.png",
        "step_validity_by_solver.png",
    ):
        chart_path = tmp_path / chart_name
        assert chart_path.exists()
        assert chart_path.stat().st_size > 0


def test_summary_metadata_is_read_from_csv(tmp_path: Path) -> None:
    csv_path = tmp_path / "results.csv"
    summary_path = tmp_path / "summary.md"
    row = {
        field: ""
        for field in CSV_FIELDS
    }
    row.update(
        {
            "evaluation_date": "2099-12-31",
            "python_version": "test-version",
            "seed": "123",
            "llm_model_name": "model-from-csv",
            "llm_response_date": "2099-12-30",
            "solver": "astar",
            "difficulty": "easy",
            "answer_correct": "1",
            "skipped": "0",
            "total_steps": "1",
            "valid_steps": "1",
            "step_count": "1",
            "elapsed_ms": "10",
            "unverified_outputs_shown": "0",
            "nodes_expanded": "1",
        }
    )
    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerow(row)

    write_summary_from_csv(csv_path, summary_path)
    summary = summary_path.read_text(encoding="utf-8")

    assert "**Evaluation date:** 2099-12-31" in summary
    assert "**Python version:** test-version" in summary
    assert "**Dataset seed:** 123" in summary
    assert "**LLM model name:** model-from-csv" in summary
    assert "**LLM response date:** 2099-12-30" in summary
