# Architecture

`src/solvex/state.py` contains the immutable equation and step models used by
the solver. `EquationState` retains the left and right expressions and solving
variable; quadratic terminal states additionally retain a canonical tuple of
all exact real roots (empty for no real roots), while a discriminant
intermediate state records its exact value. Structural equality and hashing
include this metadata so search can distinguish equation and result states.
Its `as_eq()` method produces an unevaluated equality.

`Step` records the rule, explanation, justification, and before/after states.
`classify()` identifies single-root or root-set solutions, contradictions,
identities, and equations that still need solving.

`src/solvex/parser.py` normalizes equation text, applies a character whitelist
before calling SymPy's parser, converts decimal literals to exact rationals,
and rejects unsupported symbols and non-finite values. `is_linear()` checks
degree at most one; `is_supported_equation()` checks degree at most two after
moving both sides to one side.

`src/solvex/rules.py` defines frozen `Rule` records and pure transformations
for linear equations and quadratics. Quadratic rules move all terms left,
factor over the integers, apply the zero-product property, or create a separate
discriminant state before applying the quadratic formula. The root-set
terminal state retains all roots, including repeated and empty real root sets.
Each successor includes a human-readable explanation; `move_term` offers a
separate successor for each misplaced linear term so search can choose the
order.

`src/solvex/search.py` explores those successors with BFS, A*, or greedy best
first search, rebuilding a `Step` path from parent links when a terminal state
is popped. A* tracks the best known path cost and can reopen a state when a
cheaper route is found. `max_nodes` limits non-goal state expansions. The
heuristic in `src/solvex/heuristic.py` counts six remaining-work features.
On 100 seeded generated equations, BFS measured an overestimate in 84 of 283
states along optimal paths, with a maximum gap of 1 rule application. This
heuristic is retained as a search-ordering estimate; it is not admissible.

`evaluation/generate_problems.py` creates the seeded 116-problem JSON
evaluation set by constructing equations from exact `Fraction` solutions and
quadratics from exact rational roots. The special cases cover contradictions,
identities, and invalid inputs.

`evaluation/baselines.py` exposes A*, BFS, greedy, and fixed-order solvers
through a shared `run(problem_text)` result. Every returned transition is
judged by `verifier.check_step`. The deterministic no-search solver applies
the first available successor in fixed
priority order for linear equations; for quadratics it prioritizes factoring
or the discriminant/formula path so it does not cycle between expansion and

`evaluation/run_eval.py` runs every baseline, or 15 stratified problems with
`--quick`. It writes one CSV row per problem and solver, then derives the
summary and three charts from that CSV.

`src/solvex/verifier.py` independently compares real solution sets for each
step, including every proposed quadratic root, rejects transformations that
scale both sides by a variable-dependent expression, checks candidate roots
by exact substitution, and confirms the reported solved, no-solution, or
infinite-solution status.

`src/solvex/calculus.py` is a separate deterministic differentiation pipeline.
It parses common derivative text and LaTeX, builds common power/sum/product/
quotient/chain/function rule steps, and independently compares each exact
derivative target with SymPy differentiation. It does not use a language model
and does not claim every mathematical subject.

`tests/test_properties.py` uses Hypothesis to generate equations with known
exact solutions and checks parsing, A* answers, verification, and agreement
between BFS and A*.

`src/solvex/agent.py` is the PEAS tutor-agent orchestrator. It validates
equations, rejects non-polynomial and degree-greater-than-two inputs, verifies
A* results, retries unverified results with BFS, and never returns steps unless
the verifier approves them.
`src/solvex/hints.py` creates four progressive hint levels from verified A*
paths. `src/solvex/student_checker.py` checks each submitted line by solution-
set equivalence, diagnoses common mistakes, and confirms a completed answer
against the original equation.

`src/solvex/mal_rules.py` reuses `Rule` to generate candidate student mistakes
and diagnose sign errors, partial distribution, one-sided operations, and
combining unlike terms. Partial-distribution diagnosis requires the input
`EquationState` to retain an unevaluated product or a recognizable expanded
linear form; ordinary parsing can simplify brackets and lose other source
structure.

`src/solvex/student_model.py` tracks mastery probabilities for distributing,
combining, moving terms, dividing, and clearing fractions. It uses Bayesian
updates for correct and incorrect observations, then applies the learning
transition. The Streamlit Check my work mode records line validity against the
selected skill; the sidebar displays each mastery probability and recommends
the least-mastered skill.

`src/solvex/cli.py` provides solve, hint, and student-work checking commands.
It also provides a `differentiate` command for the deterministic calculus
pipeline.
`app.py` provides the matching three-mode Streamlit interface; both route
requests through `TutorAgent`, which selects the requested search strategy.

`src/solvex/ocr.py` optionally uses local pix2tex to recognize formula text
from an uploaded image. OCR has no connection to the parser, tutor agent, or
solver. In the Streamlit Solve tab, a student must review/edit the candidate
text, explicitly copy it to the equation field, and press Solve separately;
only then does it reach normal whitelisting and parsing. Install the optional
dependency with `python -m pip install -e ".[ocr]"`. The OCR image evaluation
in `evaluation/ocr_eval.py` expects five printed and five handwritten
team-collected images plus their ground-truth manifest under
`evaluation/ocr_test_images/`. If that dataset is absent, it writes a
`not_run` report with no accuracy value.

The Differentiate tab also uses local EasyOCR for a whole printed question.
The OCR text is shown for editing. Formula pictures use pix2tex. Neither OCR
path solves or verifies; the recognized text enters the calculus parser and
deterministic derivative verifier.
