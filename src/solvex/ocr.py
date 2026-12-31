"""Optional local formula OCR that returns recognized text only."""

from collections.abc import Callable
from functools import lru_cache
from io import BytesIO
from typing import cast


class OCRUnavailable(RuntimeError):
    """Raised when the optional OCR package or model cannot be loaded."""


class OCRInputError(ValueError):
    """Raised when the uploaded bytes are not a readable image."""


class OCRRecognitionError(RuntimeError):
    """Raised when the OCR model cannot produce nonempty formula text."""


@lru_cache(maxsize=1)
def _load_latex_ocr() -> Callable[[object], object]:
    """Load pix2tex lazily so SolveX works without the optional OCR extra."""
    try:
        from pix2tex.cli import LatexOCR
    except ImportError as error:
        raise OCRUnavailable(
            "Image recognition is optional. Install SolveX with its OCR extra."
        ) from error

    try:
        return cast(Callable[[object], object], LatexOCR())
    except (ImportError, OSError, RuntimeError) as error:
        raise OCRUnavailable(
            f"The pix2tex model could not be initialized: {error}"
        ) from error


@lru_cache(maxsize=1)
def _load_text_ocr() -> Callable[[object], list[str]]:
    """Load local EasyOCR for whole-question text recognition."""
    try:
        import easyocr
    except ImportError as error:
        raise OCRUnavailable(
            "Whole-question OCR is unavailable. Install the standard SolveX dependencies."
        ) from error

    try:
        reader = easyocr.Reader(["en"], gpu=False, verbose=False)
        def read_text(image: object) -> list[str]:
            import numpy as np
            return cast(
                list[str],
                reader.readtext(np.asarray(image), detail=0, paragraph=True),
            )
        return read_text
    except (ImportError, OSError, RuntimeError, UnicodeError) as error:
        raise OCRUnavailable(
            f"The EasyOCR model could not be initialized: {error}"
        ) from error


def recognize_equation_image(image_bytes: bytes) -> str:
    """Return formula text from an image without solving or parsing it."""
    if not image_bytes:
        raise OCRInputError("The uploaded image is empty.")

    try:
        from PIL import Image, UnidentifiedImageError
    except ImportError as error:
        raise OCRUnavailable(
            "Image recognition requires Pillow; install the optional OCR extra."
        ) from error

    try:
        with Image.open(BytesIO(image_bytes)) as source:
            image = source.convert("RGB")
    except (OSError, UnidentifiedImageError, ValueError) as error:
        raise OCRInputError("The uploaded file is not a readable image.") from error

    try:
        recognized = _load_latex_ocr()(image)
    except OCRUnavailable:
        raise
    except (OSError, RuntimeError, ValueError) as error:
        raise OCRRecognitionError(f"pix2tex could not recognize the image: {error}") from error

    if not isinstance(recognized, str) or not recognized.strip():
        raise OCRRecognitionError("pix2tex returned no formula text.")
    return recognized.strip()


def recognize_question_image(image_bytes: bytes) -> str:
    """Return whole-question text from a local EasyOCR read."""
    if not image_bytes:
        raise OCRInputError("The uploaded image is empty.")

    try:
        from PIL import Image, UnidentifiedImageError
    except ImportError as error:
        raise OCRUnavailable(
            "Whole-question OCR requires Pillow; install the standard dependencies."
        ) from error

    try:
        with Image.open(BytesIO(image_bytes)) as source:
            image = source.convert("RGB")
    except (OSError, UnidentifiedImageError, ValueError) as error:
        raise OCRInputError("The uploaded file is not a readable image.") from error

    try:
        lines = _load_text_ocr()(image)
    except OCRUnavailable:
        raise
    except (OSError, RuntimeError, ValueError) as error:
        raise OCRRecognitionError(
            f"EasyOCR could not recognize the image: {error}"
        ) from error

    text = "\n".join(
        line.strip()
        for line in lines
        if isinstance(line, str) and line.strip()
    )
    if not text:
        raise OCRRecognitionError("EasyOCR returned no question text.")
    return text
