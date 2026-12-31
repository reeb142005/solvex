"""Tests for equivalence-based student-work checking."""

import pytest

from solvex.student_checker import CheckReport, check_work


def test_fully_correct_work_is_accepted_and_final_answer_confirmed() -> None:
    report = check_work("2x+3=11", ["2x=8", "x=4"])

    assert isinstance(report, CheckReport)
    assert report.first_error_index is None
    assert [line.valid for line in report.per_line] == [True, True]
    assert "final answer x = 4 is correct" in report.message


def test_sign_error_receives_a_specific_diagnosis() -> None:
    report = check_work("x+3=7", ["x=7+3"])

    assert report.first_error_index == 0
    assert not report.per_line[0].valid
    assert "without changing its sign" in report.message


def test_partial_distribution_receives_a_specific_diagnosis() -> None:
    report = check_work("2*(x+3)=10", ["2*x+3=10"])

    assert report.first_error_index == 0
    assert "multiply every term inside the brackets" in report.message


def test_skipped_equivalent_step_is_accepted() -> None:
    report = check_work("2x+3=11", ["x=4"])

    assert report.first_error_index is None
    assert report.per_line[0].valid
    assert "final answer x = 4 is correct" in report.message


def test_different_correct_order_is_accepted() -> None:
    report = check_work("2x+3=11", ["2x=11-3", "x=(11-3)/2"])

    assert report.first_error_index is None
    assert all(line.valid for line in report.per_line)
    assert "final answer x = 4 is correct" in report.message


def test_garbage_line_is_reported_at_its_index() -> None:
    report = check_work("2x+3=11", ["2x=8", "not an equation"])

    assert report.first_error_index == 1
    assert report.per_line[0].valid
    assert not report.per_line[1].valid
    assert "Line 2 is not a valid equation" in report.message


def test_unrecognized_invalid_step_includes_a_correct_next_step() -> None:
    report = check_work("2x=8", ["x=3"])

    assert report.first_error_index == 0
    assert "This line does not follow from the previous one" in report.message
    assert "2*x = 8 -> x = 4" in report.message


def test_original_parse_error_and_empty_work_are_reported() -> None:
    invalid_original = check_work("not an equation", ["x=1"])
    empty_work = check_work("x=1", [])

    assert invalid_original.first_error_index is None
    assert not invalid_original.per_line
    assert "original equation" in invalid_original.message
    assert empty_work.first_error_index is None
    assert "Submit one or more" in empty_work.message


def test_different_student_variable_is_reported_friendly() -> None:
    report = check_work("2y+3=11", ["2x=8"])

    assert report.first_error_index == 0
    assert not report.per_line[0].valid
    assert "uses variable x" in report.message
    assert "original equation uses y" in report.message


@pytest.mark.parametrize("variable", ["x", "y", "z", "a", "t", "m"])
def test_checker_accepts_any_single_letter_variable(variable: str) -> None:
    report = check_work(
        f"2{variable}+3=11",
        [f"2{variable}=8", f"{variable}=4"],
    )

    assert report.first_error_index is None
    assert all(line.valid for line in report.per_line)
    assert f"final answer {variable} = 4 is correct" in report.message
