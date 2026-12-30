"""Bayesian Knowledge Tracing model for algebra transformation skills."""

from dataclasses import dataclass, field

SKILLS = ("distribute", "combine", "move terms", "divide", "fractions")


@dataclass(frozen=True)
class BKTParameters:
    """Keep the four shared Bayesian Knowledge Tracing probabilities together."""

    prior_known: float = 0.3  # P(L0): initially knows a skill.
    learn: float = 0.1  # P(T): learns the skill during one opportunity.
    slip: float = 0.1  # P(S): a known learner answers incorrectly.
    guess: float = 0.2  # P(G): an unknown learner answers correctly by guessing.


BKT_PARAMETERS = BKTParameters()


@dataclass
class StudentModel:
    """Track the probability that a student has mastered each algebra skill."""

    mastery: dict[str, float] = field(
        default_factory=lambda: {
            skill: BKT_PARAMETERS.prior_known for skill in SKILLS
        }
    )

    def observe(self, skill: str, correct: bool) -> float:
        """Update one skill from an observed correct or incorrect response."""
        if skill not in self.mastery:
            raise ValueError(f"Unknown skill: {skill}")

        known = self.mastery[skill]
        parameters = BKT_PARAMETERS
        if correct:
            # Bayes' rule: P(K|correct) = L(1-S) /
            # [L(1-S) + (1-L)G]. The two denominator terms are the
            # likelihood-weighted cases "known and correct" and "unknown but
            # guessed correctly".
            numerator = known * (1 - parameters.slip)
            denominator = numerator + (1 - known) * parameters.guess
        else:
            # Bayes' rule: P(K|incorrect) = LS /
            # [LS + (1-L)(1-G)]. The denominator covers a known learner who
            # slipped and an unknown learner who failed to guess correctly.
            numerator = known * parameters.slip
            denominator = numerator + (1 - known) * (1 - parameters.guess)

        posterior = numerator / denominator
        # Learning transition: L_new = posterior + (1-posterior)T,
        # accounting for learning T among students not already known.
        updated = posterior + (1 - posterior) * parameters.learn
        self.mastery[skill] = updated
        return updated


def choose_next_difficulty(model: StudentModel) -> str:
    """Return the least-mastered skill, breaking ties in the declared order."""
    return min(SKILLS, key=lambda skill: model.mastery[skill])
