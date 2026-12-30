"""Optional language-model rewording for already-verified solver steps."""

from __future__ import annotations

import http.client
import json
import logging
import os
import re
import threading
from abc import ABC, abstractmethod
from typing import Sequence
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from dotenv import load_dotenv

from solvex.state import Step
from solvex.verifier import check_step

LOGGER = logging.getLogger(__name__)
REQUEST_TIMEOUT_SECONDS = 20
_NUMBER_PATTERN = re.compile(
    r"(?<![\w.])[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?(?![\w.])"
)
_counter_lock = threading.Lock()
_guardrail_fires = 0


class LLMError(RuntimeError):
    """Report a provider request or response failure."""


class LLMConfigurationError(ValueError):
    """Report an incomplete or unsupported provider configuration."""


class LLMClient(ABC):
    """Define the interface for optional language-model providers."""

    @abstractmethod
    def complete(self, prompt: str) -> str:
        """Return a text completion for the supplied prompt."""


class GeminiLLMClient(LLMClient):
    """Call the Google Gemini generateContent REST endpoint."""

    def __init__(
        self, api_key: str, model: str, temperature: float | None = None
    ) -> None:
        """Create a Gemini client using explicit environment-derived values."""
        if not api_key.strip():
            raise LLMConfigurationError("LLM_API_KEY must not be empty.")
        if not model.strip():
            raise LLMConfigurationError("LLM_MODEL must not be empty.")
        if temperature is not None and not 0 <= temperature <= 2:
            raise LLMConfigurationError("Temperature must be between 0 and 2.")
        self._api_key = api_key.strip()
        self._model = model.strip()
        self._temperature = temperature

    @property
    def model_name(self) -> str:
        """Return the exact configured model name without exposing credentials."""
        return self._model

    def complete(self, prompt: str) -> str:
        """Submit a prompt and return Gemini's first text response."""
        model = quote(self._model, safe="")
        body: dict[str, object] = {"contents": [{"parts": [{"text": prompt}]}]}
        if self._temperature is not None:
            body["generationConfig"] = {"temperature": self._temperature}
        request = Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self._api_key,
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (URLError, TimeoutError, OSError, http.client.HTTPException) as error:
            raise LLMError(f"Gemini request failed: {error}") from error
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise LLMError("Gemini returned an unreadable response.") from error

        try:
            completion = payload["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as error:
            raise LLMError("Gemini response did not contain completion text.") from error
        if not isinstance(completion, str):
            raise LLMError("Gemini response completion was not text.")
        return completion


class FakeLLMClient(LLMClient):
    """Return scripted completions for deterministic offline tests."""

    def __init__(self, responses: str | Sequence[str]) -> None:
        """Create a fake client from one response or a response sequence."""
        self._responses = (
            [responses] if isinstance(responses, str) else list(responses)
        )
        if not self._responses:
            raise ValueError("At least one scripted response is required.")
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> str:
        """Record the prompt and return the next scripted response."""
        self.prompts.append(prompt)
        if len(self._responses) > 1:
            return self._responses.pop(0)
        return self._responses[0]


def create_client_from_env(
    temperature: float | None = None,
) -> LLMClient | None:
    """Create the configured provider client, or return None without a key."""
    load_dotenv()
    api_key = os.getenv("LLM_API_KEY", "").strip()
    if not api_key:
        return None

    provider = (
        os.getenv("LLM_PROVIDER", "")
        .strip()
        .lower()
        .replace("_", " ")
        .replace("-", " ")
    )
    if provider not in {"google", "gemini", "google gemini"}:
        raise LLMConfigurationError(
            "Set LLM_PROVIDER to 'google' or 'gemini' to use the configured API key."
        )
    model = os.getenv("LLM_MODEL", "").strip()
    if not model:
        raise LLMConfigurationError("Set LLM_MODEL to a Gemini model name.")
    return GeminiLLMClient(api_key, model, temperature=temperature)


def get_guardrail_fire_count() -> int:
    """Return the number of model outputs rejected for introducing numbers."""
    with _counter_lock:
        return _guardrail_fires


def _step_source(step: Step) -> dict[str, str]:
    """Return only verified step data to be included in the model prompt."""
    return {
        "before": step.before.pretty(),
        "after": step.after.pretty(),
        "explanation": step.explanation,
        "justification": step.justification,
    }


def _verified_steps(steps: Sequence[Step]) -> bool:
    """Check transitions and path continuity before exposing steps to a model."""
    previous: Step | None = None
    for step in steps:
        if not check_step(step.before, step.after).ok:
            return False
        if previous is not None and previous.after != step.before:
            return False
        previous = step
    return True


def _parse_rewordings(response: str, expected: int) -> list[str] | None:
    """Parse the required JSON array of one sentence per verified step."""
    try:
        parsed = json.loads(response)
    except json.JSONDecodeError:
        return None
    if (
        not isinstance(parsed, list)
        or len(parsed) != expected
        or any(not isinstance(item, str) or not item.strip() for item in parsed)
    ):
        return None
    return [item.strip() for item in parsed]


def _numbers(text: str) -> set[str]:
    """Extract signed numeric tokens for the output guardrail."""
    return {match.group(0) for match in _NUMBER_PATTERN.finditer(text)}


def explain_steps(steps: Sequence[Step], client: LLMClient | None = None) -> list[str]:
    """Reword verified steps, falling back to stored explanations when needed.

    An explicitly supplied client is useful for offline testing and is used
    without requiring environment credentials. The default provider is only
    created when a non-empty LLM_API_KEY is configured.
    """
    global _guardrail_fires

    templates = [step.explanation for step in steps]
    if not steps:
        return []
    if not _verified_steps(steps):
        LOGGER.warning(
            "Skipping LLM rewording because the supplied steps failed verification."
        )
        return templates

    active_client = client if client is not None else create_client_from_env()
    if active_client is None:
        return templates

    verified_data = [_step_source(step) for step in steps]
    prompt = (
        "Reword each verified algebra step's explanation as one friendly sentence "
        "for a school student. Do not change any number, add mathematical work, "
        "or invent a transformation. Return only a JSON array with exactly one "
        "string per step.\nVerified steps:\n"
        + json.dumps(verified_data, ensure_ascii=True)
    )
    try:
        response = active_client.complete(prompt)
    except LLMError as error:
        LOGGER.warning("LLM rewording unavailable; using verified templates: %s", error)
        return templates

    rewordings = _parse_rewordings(response, len(steps))
    if rewordings is None:
        LOGGER.warning(
            "LLM returned an invalid rewording format; using verified templates."
        )
        return templates

    result: list[str] = []
    for step, rewording in zip(steps, rewordings):
        verified_numbers = _numbers(json.dumps(_step_source(step)))
        if not _numbers(rewording).issubset(verified_numbers):
            with _counter_lock:
                _guardrail_fires += 1
            result.append(step.explanation)
            continue
        result.append(rewording)
    return result
