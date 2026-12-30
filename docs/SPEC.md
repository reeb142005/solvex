# SolveX specification

## 1. Problem statement

Answer-only maths apps can give a wrong answer or leave a student unable to
understand how it was obtained. SolveX is a step-by-step algebra tutor: it
shows a sequence of transformations, and **every step must be machine-verified**
before it is shown as valid. The language model, when enabled, may explain
verified work but must not choose or determine the answer.

## 2. Scope

SolveX solves linear equations in one variable, `x`, with integer or fraction
coefficients. Supported forms include brackets, fractions, and variables on
both sides of the equality. The parser must reject unsupported input rather
than silently interpreting it.

The quadratic stretch goal is implemented: SolveX also supports polynomial
equations of degree two in `x`, returning the complete set of real roots.
Factorization is used when the quadratic factors into integer linear factors;
otherwise the solver records the discriminant and applies the quadratic
formula with exact SymPy values.

Out of scope: inequalities, systems of equations, and word problems.
Polynomials of degree greater than two are unsupported. Exact syntax,
whitelist grammar, and supported fraction notation: **TODO**.

## 3. Modes: inputs and outputs

| Mode | Inputs | Outputs |
|---|---|---|
| **Solve** | Equation text | A sequence of algebra steps with each step marked/treated as verified, followed by the solution classification: a value for `x`, no solution, or infinitely many solutions. Exact response format: **TODO**. |
| **Hint** | Equation text; hint level | A hint for progressing on that equation. Hint levels and how much information each reveals: **TODO**. |
| **Check my work** | Equation text; student's ordered solution lines; skill being practiced | The first line that fails verification and a diagnosis. Line syntax and diagnosis categories: **TODO**. If no submitted line is wrong, report that all submitted lines were verified; handling an incomplete solution: **TODO**. Each submitted line also updates the selected skill's mastery estimate. |

## 4. PEAS for the tutor agent

| Element | Description |
|---|---|
| **Performance** | Correct solution classification; sound, machine-verified steps; useful hints and mistake diagnoses; clear explanations. Quantitative targets: **TODO**. |
| **Environment** | A student working on supported linear or quadratic equations, using SolveX online or offline. Exact deployment/device assumptions: **TODO**. |
| **Actuators** | Display a solution and its steps, provide a hint, or return a first-error diagnosis. |
| **Sensors** | Equation text, selected mode, hint level when applicable, and student-entered lines when checking work. |

## 5. Constraints

- The language model may only reword or explain already-verified steps. It
  never decides an answer or generates an unverified step for presentation.
- Use exact rational arithmetic throughout; do not use floating-point numbers.
- Whitelist input before parsing. Reject malformed or unsupported input.
- Do not store or commit secrets in the repository. API credentials, if used,
  must be supplied outside version control.
- The complete system must work offline without an API key. LLM integration is
  optional and must not be required for solving, verification, hints, or work
  checking.

## 6. Acceptance tests

Expected outcomes for v1. Invalid inputs must be rejected before solving.
Their exact user-facing error text is **TODO**.

| # | Input | Expected outcome |
|---:|---|---|
| 1 | `2x + 3 = 11` | `x = 4` |
| 2 | `3(x - 2) = 12` | `x = 6` |
| 3 | `x/2 + 3 = 7` | `x = 8` |
| 4 | `2x + 5 = x + 9` | `x = 4` |
| 5 | `(x + 1)/3 = 2` | `x = 5` |
| 6 | `2(x + 3) = 2x + 6` | Infinitely many solutions |
| 7 | `2(x + 1) = 2x + 5` | No solution |
| 8 | `(3/4)x - 1/2 = 1` | `x = 2` |
| 9 | `5 - 2(x - 1) = x + 1` | `x = 2` |
| 10 | `x + = 3` | Invalid: malformed equation |
| 11 | `2y + 1 = 5` | Invalid: variable other than `x` |
| 12 | `__import__('os')` | Invalid: not an equation in the input whitelist |
| 13 | `x^2 - 5x + 6 = 0` | `x` is `2` or `3` |
| 14 | `x^2 - 2 = 0` | `x` is `-sqrt(2)` or `sqrt(2)` |
| 15 | `x^2 + 1 = 0` | No real solution |
| 16 | `x^3 = 4` | Unsupported degree; no solution is guessed |

For every accepted solvable input, verify every displayed transformation
exactly; do not accept a correct final answer as a substitute for step checks.

The Streamlit sidebar displays Bayesian Knowledge Tracing mastery estimates
for distributing, combining, moving terms, dividing, and clearing fractions.
The Check my work mode defaults the skill selector to the least-mastered skill.

## 7. Evaluation plan

Compare solvers on a generated set of 116 equations: 30 each at easy, medium,
and hard difficulty, 20 quadratics, plus two each of no-solution, identity,
and invalid cases. The default generation seed is 42, and the JSON header
records the seed and generator version. Solvable equations are built backwards
from exact rational solutions or, for quadratics, exact rational roots. Split
and numerical acceptance thresholds: **TODO**.

**Metrics:** final classification/answer accuracy; fraction of displayed
steps accepted by the machine verifier (target: all); first-wrong-line
detection accuracy for Check my work; hint usefulness measure: **TODO**;
latency and offline completion rate. Metric definitions and target values:
**TODO**.

**Baselines:**

- Breadth-first search (BFS) versus A* search over the same verified
  transformations; compare solution rate, search effort, and solution length.
- A fixed-order rule solver without search; compare correctness and coverage.
- LLM-only solver without machine verification, as an evaluation baseline
  only. Compare answer and step correctness with the same independent step
  verifier; it is not an allowed production decision-maker. Without an API key,
  this baseline is skipped. Responses are cached under `evaluation/cache/` and
  include the exact model name and generation date.

`evaluation/run_eval.py` writes one row per problem and solver to
`evaluation/results/results.csv`. It generates `summary.md` and the accuracy,
search-effort, and step-validity charts from that CSV; `--quick` selects 15
problems for a smoke run, stratified across all five difficulty/status tiers.
The summary records the evaluation date, Python
version, data seed, and configured LLM model.
