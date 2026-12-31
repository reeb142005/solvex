"""Tests for optional formula-only image recognition."""

from io import BytesIO

import pytest
from PIL import Image

import solvex.ocr as ocr


def _png_bytes() -> bytes:
    """Create an in-memory image so OCR tests need no fixture files."""
    buffer = BytesIO()
    Image.new("RGB", (8, 8), "white").save(buffer, format="PNG")
    return buffer.getvalue()


def test_recognize_equation_image_returns_text_without_parsing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        ocr,
        "_load_latex_ocr",
        lambda: lambda _image: r"\frac{x}{2}=3",
    )

    recognized = ocr.recognize_equation_image(_png_bytes())

    assert recognized == r"\frac{x}{2}=3"


@pytest.mark.parametrize("image_bytes", [b"", b"not an image"])
def test_recognize_equation_image_rejects_empty_or_unreadable_bytes(
    image_bytes: bytes,
) -> None:
    with pytest.raises(ocr.OCRInputError):
        ocr.recognize_equation_image(image_bytes)


def test_recognize_equation_image_reports_missing_optional_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing_model() -> object:
        raise ocr.OCRUnavailable("Install the optional OCR extra.")

    monkeypatch.setattr(ocr, "_load_latex_ocr", missing_model)

    with pytest.raises(ocr.OCRUnavailable, match="optional OCR extra"):
        ocr.recognize_equation_image(_png_bytes())


def test_recognize_equation_image_rejects_empty_model_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ocr, "_load_latex_ocr", lambda: lambda _image: "  ")

    with pytest.raises(ocr.OCRRecognitionError, match="no formula text"):
        ocr.recognize_equation_image(_png_bytes())


def test_recognize_question_image_returns_whole_question_text(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        ocr,
        "_load_text_ocr",
        lambda: lambda _image: [
            "Differentiate x^2",
            "with respect to x",
        ],
    )

    recognized = ocr.recognize_question_image(_png_bytes())

    assert recognized == "Differentiate x^2\nwith respect to x"
