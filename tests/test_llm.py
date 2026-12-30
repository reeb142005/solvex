"""Tests for optional, guarded language-model step rewording."""

import json
from urllib.error import URLError

import pytest

from solvex import llm
from solvex.parser import parse_equation
from solvex.state import Step


def _step() -> Step:
    """Create one equivalent, verified transformation for tests."""
    return Step(
        rule_name="move_term",
        explanation="Subtract 3 from both sides.",
        justification="Doing the same operation to both sides keeps the equation balanced.",
        before=parse_equation("2x+3=11"),
        after=parse_equation("2x=8"),
    )


def test_explain_steps_uses_templates_when_no_key_is_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)

    assert llm.explain_steps([_step()]) == ["Subtract 3 from both sides."]


def test_fake_client_rewords_verified_steps_without_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_API_KEY", "")
    client = llm.FakeLLMClient('["Subtract 3 from each side to keep it balanced."]')

    result = llm.explain_steps([_step()], client)

    assert result == ["Subtract 3 from each side to keep it balanced."]
    assert len(client.prompts) == 1
    assert "2*x + 3 = 11" in client.prompts[0]
    assert "2*x = 8" in client.prompts[0]
    assert "unverified input" not in client.prompts[0]


def test_changed_number_triggers_guardrail_and_uses_template() -> None:
    initial_count = llm.get_guardrail_fire_count()
    client = llm.FakeLLMClient('["Subtract 3 from both sides to get 2x = 9."]')

    result = llm.explain_steps([_step()], client)

    assert result == ["Subtract 3 from both sides."]
    assert llm.get_guardrail_fire_count() == initial_count + 1


def test_invalid_or_unverified_steps_are_never_sent_to_client() -> None:
    wrong_step = Step(
        rule_name="wrong",
        explanation="Use the stored explanation.",
        justification="",
        before=parse_equation("2x=8"),
        after=parse_equation("x=3"),
    )
    client = llm.FakeLLMClient('["A changed step."]')

    assert llm.explain_steps([wrong_step], client) == ["Use the stored explanation."]
    assert client.prompts == []


def test_empty_steps_do_not_call_client() -> None:
    client = llm.FakeLLMClient("[]")

    assert llm.explain_steps([], client) == []
    assert client.prompts == []


def test_invalid_model_output_uses_templates() -> None:
    client = llm.FakeLLMClient("not JSON")

    assert llm.explain_steps([_step()], client) == ["Subtract 3 from both sides."]


def test_client_from_environment_requires_supported_provider_and_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_PROVIDER", "Google Gemini")
    monkeypatch.setenv("LLM_MODEL", "gemini-test")

    client = llm.create_client_from_env()

    assert isinstance(client, llm.GeminiLLMClient)
    monkeypatch.setenv("LLM_PROVIDER", "unsupported")
    with pytest.raises(llm.LLMConfigurationError, match="LLM_PROVIDER"):
        llm.create_client_from_env()


def test_gemini_client_sends_api_request_with_twenty_second_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeResponse:
        def __enter__(self) -> "FakeResponse":
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def read(self) -> bytes:
            return json.dumps(
                {
                    "candidates": [
                        {"content": {"parts": [{"text": "Friendly rewording."}]}}
                    ]
                }
            ).encode("utf-8")

    observed: dict[str, object] = {}

    def fake_urlopen(request: object, timeout: int) -> FakeResponse:
        observed["request"] = request
        observed["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(llm, "urlopen", fake_urlopen)
    client = llm.GeminiLLMClient("test-key", "gemini-test", temperature=0)

    assert client.complete("verified step data") == "Friendly rewording."
    assert observed["timeout"] == 20
    request = observed["request"]
    assert request.headers["X-goog-api-key"] == "test-key"
    assert "gemini-test:generateContent" in request.full_url
    assert json.loads(request.data)["generationConfig"]["temperature"] == 0
    assert client.model_name == "gemini-test"


def test_gemini_network_errors_become_llm_errors_and_fall_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_urlopen(*_args: object, **_kwargs: object) -> None:
        raise URLError("offline")

    monkeypatch.setattr(llm, "urlopen", fail_urlopen)
    client = llm.GeminiLLMClient("test-key", "gemini-test")

    with pytest.raises(llm.LLMError, match="request failed"):
        client.complete("prompt")
    assert llm.explain_steps([_step()], client) == ["Subtract 3 from both sides."]
