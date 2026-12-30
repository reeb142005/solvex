"""Tests for honest OCR image-evaluation reports."""

import json
from pathlib import Path

import pytest

from evaluation.ocr_eval import evaluate_ocr, main
from solvex.ocr import OCRRecognitionError


def _write_manifest(data_dir: Path, missing_id: str | None = None) -> None:
    """Create five printed and five handwritten local image records."""
    records = []
    for category in ("printed", "handwritten"):
        for index in range(1, 6):
            image_id = f"{category}-{index}"
            relative_path = Path(category) / f"{index}.png"
            image_path = data_dir / relative_path
            image_path.parent.mkdir(parents=True, exist_ok=True)
            if image_id != missing_id:
                image_path.write_bytes(image_id.encode("utf-8"))
            records.append(
                {
                    "id": image_id,
                    "category": category,
                    "file": str(relative_path),
                    "expected_text": "x+1=2",
                }
            )
    (data_dir / "manifest.json").write_text(
        json.dumps({"images": records}),
        encoding="utf-8",
    )


def test_evaluate_ocr_records_mismatches_and_recognition_failures(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "images"
    data_dir.mkdir()
    _write_manifest(data_dir)
    report_path = tmp_path / "results.json"

    def recognize(image_bytes: bytes) -> str:
        image_id = image_bytes.decode("utf-8")
        if image_id == "handwritten-1":
            raise OCRRecognitionError("test recognition failure")
        if image_id == "printed-1":
            return "x+1=3"
        return "x+1=2"

    report = evaluate_ocr(data_dir, report_path, recognizer=recognize)

    assert report["status"] == "complete"
    assert "dataset_directory" not in report
    assert report["correct"] == 8
    assert report["total"] == 10
    assert report["accuracy"] == 0.8
    assert report["by_category"]["printed"] == {
        "correct": 4,
        "total": 5,
        "accuracy": 0.8,
    }
    assert report["by_category"]["handwritten"]["correct"] == 4
    assert report["failure_count"] == 2
    assert report["results"][0]["status"] == "mismatch"
    assert report["results"][5]["status"] == "ocr_error"
    assert json.loads(report_path.read_text(encoding="utf-8")) == report


def test_evaluate_ocr_counts_missing_images_as_failures(tmp_path: Path) -> None:
    data_dir = tmp_path / "images"
    data_dir.mkdir()
    _write_manifest(data_dir, missing_id="printed-1")

    report = evaluate_ocr(
        data_dir,
        tmp_path / "results.json",
        recognizer=lambda _image: "x+1=2",
    )

    assert report["correct"] == 9
    assert report["failure_count"] == 1
    assert report["results"][0]["status"] == "missing_image"


def test_missing_image_corpus_is_reported_as_not_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "nested" / "ocr-results.json"

    exit_code = main(["--data-dir", str(tmp_path / "missing"), "--output", str(output)])

    report = json.loads(output.read_text(encoding="utf-8"))
    assert exit_code == 1
    assert report["status"] == "not_run"
    assert report["accuracy"] is None
    assert "dataset_directory" not in report
    assert report["results"] == []
    assert "accuracy was not measured" in capsys.readouterr().err


def test_manifest_requires_exactly_five_images_per_category(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "images"
    data_dir.mkdir()
    _write_manifest(data_dir)
    manifest_path = data_dir / "manifest.json"
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    payload["images"][0]["category"] = "handwritten"
    manifest_path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValueError, match="five printed and five handwritten"):
        evaluate_ocr(data_dir, tmp_path / "results.json", recognizer=lambda _image: "")
