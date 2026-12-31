"""Tests for the shared comparison interface across evaluation baselines."""

import pytest

import evaluation.baselines as baselines


@pytest.mark.parametrize(
    "baseline",
    [
        baselines.AStarBaseline(),
        baselines.BFSBaseline(),
        baselines.GreedyBaseline(),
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
