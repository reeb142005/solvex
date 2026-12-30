"""Tests for Bayesian Knowledge Tracing updates and skill selection."""

import pytest

from solvex.student_model import SKILLS, StudentModel, choose_next_difficulty


def test_two_consecutive_bayesian_updates_match_hand_computed_values() -> None:
    model = StudentModel()

    after_correct = model.observe("distribute", correct=True)
    after_incorrect = model.observe("distribute", correct=False)

    # From L=0.3, the correct-response posterior is 27/41; after learning T,
    # the mastery is 142/205 (about 0.6926829268).
    assert after_correct == pytest.approx(0.6926829268292683)
    # From L=142/205, the incorrect-response posterior is 71/323; after
    # learning T, mastery is 481/1615 (about 0.2978328173).
    assert after_incorrect == pytest.approx(0.2978328173374613)
    assert all(
        model.mastery[skill] == pytest.approx(0.3)
        for skill in SKILLS
        if skill != "distribute"
    )


def test_each_skill_starts_at_the_shared_prior() -> None:
    model = StudentModel()

    assert model.mastery == {skill: 0.3 for skill in SKILLS}


def test_choose_next_difficulty_targets_the_weakest_skill() -> None:
    model = StudentModel()
    model.mastery.update(
        {
            "distribute": 0.8,
            "combine": 0.4,
            "move terms": 0.2,
            "divide": 0.6,
            "fractions": 0.5,
        }
    )

    assert choose_next_difficulty(model) == "move terms"


def test_choose_next_difficulty_uses_declared_order_for_ties() -> None:
    assert choose_next_difficulty(StudentModel()) == SKILLS[0]


def test_observe_rejects_unknown_skills() -> None:
    with pytest.raises(ValueError, match="Unknown skill"):
        StudentModel().observe("quadratics", correct=True)
