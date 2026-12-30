"""Evaluate optional formula OCR against a small, locally collected image set."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any, Callable

from solvex.ocr import (
    OCRInputError,
    OCRRecognitionError,
    OCRUnavailable,
    recognize_equation_image,
)

DEFAULT_DATA_DIR = Path(__file__).resolve().parent / "ocr_test_images"
DEFAULT_REPORT = Path(__file__).resolve().parent / "results" / "ocr_results.json"
CATEGORIES = ("printed", "handwritten")
REQUIRED_PER_CATEGORY = 5
REQUIRED_IMAGES = REQUIRED_PER_CATEGORY * len(CATEGORIES)
OCR_FAILURES = (OCRInputError, OCRRecognitionError, OCRUnavailable, OSError)
Recognizer = Callable[[bytes], str]


def _normalize_text(value: str) -> str:
    """Normalize whitespace only so mathematical content remains exact."""
    return " ".join(value.strip().split())


def _load_cases(data_dir: Path) -> list[dict[str, str]]:
    """Load and validate ten manifest entries with five images per category."""
    manifest_path = data_dir / "manifest.json"
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("images"), list):
        raise ValueError("The OCR manifest must contain an images array.")

    cases = payload["images"]
    if len(cases) != REQUIRED_IMAGES:
        raise ValueError(
            f"The OCR manifest must contain exactly {REQUIRED_IMAGES} images."
        )

    validated = []
    seen_ids = set()
    category_counts: Counter[str] = Counter()
    required_fields = {"id", "category", "file", "expected_text"}
    for case in cases:
        if not isinstance(case, dict) or not required_fields.issubset(case):
            raise ValueError(
                "Each OCR image entry needs id, category, file, and expected_text."
            )
        if not all(isinstance(case[field], str) for field in required_fields):
            raise ValueError("OCR manifest fields must be strings.")
        if case["category"] not in CATEGORIES:
            raise ValueError(f"Unknown OCR image category: {case['category']}")
        if not case["id"] or case["id"] in seen_ids:
            raise ValueError("OCR image IDs must be nonempty and unique.")
        if not case["file"] or not case["expected_text"]:
            raise ValueError("OCR image paths and expected text must be nonempty.")
        relative_path = Path(case["file"])
        if relative_path.is_absolute():
            raise ValueError("OCR image paths must be relative to the dataset directory.")
        resolved_path = (data_dir / relative_path).resolve()
        if data_dir.resolve() not in resolved_path.parents:
            raise ValueError("OCR image paths must stay inside the dataset directory.")

        seen_ids.add(case["id"])
        category_counts[case["category"]] += 1
        validated.append(
            {
                "id": case["id"],
                "category": case["category"],
                "file": str(relative_path),
                "expected_text": case["expected_text"],
            }
        )

    if any(category_counts[category] != REQUIRED_PER_CATEGORY for category in CATEGORIES):
        raise ValueError("The OCR manifest needs five printed and five handwritten images.")
    return validated


def _not_run_report() -> dict[str, Any]:
    """Describe a missing local image corpus without inventing accuracy."""
    return {
        "status": "not_run",
        "evaluation_date": date.today().isoformat(),
        "required_images": {
            category: REQUIRED_PER_CATEGORY for category in CATEGORIES
        },
        "accuracy": None,
        "results": [],
        "reason": "No manifest.json was found; OCR accuracy was not measured.",
    }


def evaluate_ocr(
    data_dir: Path = DEFAULT_DATA_DIR,
    report_path: Path = DEFAULT_REPORT,
    recognizer: Recognizer | None = None,
) -> dict[str, Any]:
    """Run exact-text recognition scoring and persist every case outcome."""
    manifest_path = data_dir / "manifest.json"
    if not manifest_path.exists():
        report = _not_run_report()
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=True) + "\n",
            encoding="utf-8",
        )
        return report

    cases = _load_cases(data_dir)
    recognize = recognizer or recognize_equation_image
    results = []
    for case in cases:
        image_path = data_dir / case["file"]
        row: dict[str, Any] = {
            "id": case["id"],
            "category": case["category"],
            "file": case["file"],
            "expected_text": case["expected_text"],
            "recognized_text": None,
            "correct": False,
            "status": "not_attempted",
            "error": None,
        }
        if not image_path.is_file():
            row["status"] = "missing_image"
            row["error"] = "The image file is missing."
            results.append(row)
            continue
        try:
            image_bytes = image_path.read_bytes()
        except OSError as error:
            row["status"] = "read_error"
            row["error"] = str(error)
            results.append(row)
            continue

        try:
            recognized_text = recognize(image_bytes)
        except OCR_FAILURES as error:
            row["status"] = "ocr_error"
            row["error"] = f"{type(error).__name__}: {error}"
        else:
            row["status"] = "recognized"
            row["recognized_text"] = recognized_text
            row["correct"] = _normalize_text(recognized_text) == _normalize_text(
                case["expected_text"]
            )
            if not row["correct"]:
                row["status"] = "mismatch"
        results.append(row)

    correct_count = sum(bool(row["correct"]) for row in results)
    by_category: dict[str, dict[str, int | float]] = {}
    for category in CATEGORIES:
        category_results = [
            row for row in results if row["category"] == category
        ]
        category_correct = sum(bool(row["correct"]) for row in category_results)
        by_category[category] = {
            "correct": category_correct,
            "total": len(category_results),
            "accuracy": category_correct / REQUIRED_PER_CATEGORY,
        }

    report = {
        "status": "complete",
        "evaluation_date": date.today().isoformat(),
        "comparison": "exact text after whitespace-only normalization",
        "correct": correct_count,
        "total": REQUIRED_IMAGES,
        "accuracy": correct_count / REQUIRED_IMAGES,
        "by_category": by_category,
        "failure_count": sum(not bool(row["correct"]) for row in results),
        "results": results,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return report


def main(argv: list[str] | None = None) -> int:
    """Run OCR evaluation and distinguish missing data from measured results."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args(argv)
    try:
        report = evaluate_ocr(args.data_dir, args.output)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        print(f"OCR evaluation failed: {error}", file=sys.stderr)
        return 1

    if report["status"] == "not_run":
        print(report["reason"], file=sys.stderr)
        print(f"Wrote status report to {args.output}")
        return 1
    print(
        f"Wrote OCR results to {args.output}: "
        f"{report['correct']}/{report['total']} exact matches."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
