"""Tests for the shared comparison interface across evaluation baselines."""

import json
from datetime import date
from pathlib import Path

import pytest

import evaluation.baselines as baselines
from solvex.llm import GeminiLLMClient


@pytest.mark.parametrize(
    "baseline",
    [
        baselines.AStarBaseline(),
        baselines.BFSBaseline(),
        baselines.FixedOrderBaseline(),
    ],
)
def test_native_baselines_return_shared_results_with_verified_steps(
    baseline: object,
) -> None:
    result = baseline.run("2x+3=11")

    assert result.final_answer == "4"
    assert result.status == "solved"
    assert result.seconds >= 0
    assert result.steps
    assert result.step_validity == [True] * len(result.steps)
    assert result.unverified_outputs_shown == 0
    if isinstance(baseline, baselines.FixedOrderBaseline):
        assert result.nodes_expanded is None
    else:
        assert result.nodes_expanded is not None


def test_native_baseline_reports_invalid_input() -> None:
    result = baselines.AStarBaseline().run("x + = 3")

    assert result.final_answer is None
    assert result.status == "invalid"
    assert result.message


def test_llm_baseline_skips_without_an_api_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)

    result = baselines.LLMOnlyBaseline(cache_dir=tmp_path).run("2x+3=11")

    assert result.skipped
    assert result.status == "skipped"
    assert "LLM_API_KEY is not configured" in result.message


def test_llm_baseline_caches_response_and_checks_each_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    response_text = (
        'Model result:\n```json\n{"steps": ['
        '"1. 2x+3=11 -> 2x=8", "2. 2x=8 -> x=4"], "answer": "x = 4"}\n```'
    )

    class ScriptedClient(GeminiLLMClient):
        def __init__(self) -> None:
            super().__init__("not-a-real-key", "gemini-exact-test-model", temperature=0)
            self.calls = 0

        def complete(self, prompt: str) -> str:
            self.calls += 1
            assert "Equation: 2x+3=11" in prompt
            assert "A*" not in prompt
            return response_text

    client = ScriptedClient()

    def create_fake_client(*, temperature: float) -> GeminiLLMClient:
        assert temperature == 0
        return client

    monkeypatch.setattr(
        baselines, "create_client_from_env", create_fake_client
    )
    baseline = baselines.LLMOnlyBaseline(cache_dir=tmp_path)

    first = baseline.run("2x+3=11")
    second = baseline.run("2x+3=11")

    assert client.calls == 1
    assert first.final_answer == "4"
    assert first.steps == [
        ("2x+3=11", "2x=8"),
        ("2x=8", "x=4"),
    ]
    assert first.step_validity == [True, True]
    assert first.unverified_outputs_shown == 3
    assert first.model_name == "gemini-exact-test-model"
    assert first.model_date == date.today().isoformat()
    assert second.model_name == first.model_name
    assert second.model_date == first.model_date
    cached_files = list(tmp_path.glob("*.json"))
    assert len(cached_files) == 1
    cached_data = json.loads(cached_files[0].read_text(encoding="utf-8"))
    assert "not-a-real-key" not in cached_files[0].read_text(encoding="utf-8")
    assert cached_data["temperature"] == 0


@pytest.mark.parametrize(
    ("answer", "expected_answer", "expected_status"),
    [
        ("No solution", None, "no_solution"),
        ("Infinitely many solutions", None, "infinite"),
        ("Invalid equation", None, "invalid"),
    ],
)
def test_llm_baseline_normalizes_terminal_classifications(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    answer: str,
    expected_answer: str | None,
    expected_status: str,
) -> None:
    class ScriptedClient(GeminiLLMClient):
        def __init__(self) -> None:
            super().__init__("not-a-real-key", "gemini-test", temperature=0)

        def complete(self, prompt: str) -> str:
            del prompt
            return json.dumps({"steps": [], "answer": answer})

    monkeypatch.setattr(
        baselines,
        "create_client_from_env",
        lambda *, temperature: ScriptedClient(),
    )

    result = baselines.LLMOnlyBaseline(cache_dir=tmp_path).run("2x+1=2x+3")

    assert result.final_answer == expected_answer
    assert result.status == expected_status


@pytest.mark.parametrize(
    ("model_steps", "expected_validity"),
    [
        (["not an equation transition"], [False]),
        (["2x=8 -> x=3"], [False]),
    ],
)
def test_unparseable_and_invalid_llm_steps_fail_the_same_checker(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    model_steps: list[str],
    expected_validity: list[bool],
) -> None:
    class ScriptedClient(GeminiLLMClient):
        def __init__(self) -> None:
            super().__init__("not-a-real-key", "gemini-test", temperature=0)

        def complete(self, prompt: str) -> str:
            del prompt
            return json.dumps({"steps": model_steps, "answer": "4"})

    monkeypatch.setattr(
        baselines,
        "create_client_from_env",
        lambda *, temperature: ScriptedClient(),
    )

    result = baselines.LLMOnlyBaseline(cache_dir=tmp_path).run("2x+3=11")

    assert result.step_validity == expected_validity
    assert result.message == "0 of 1 LLM steps passed check_step."
