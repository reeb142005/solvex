# AI usage log

Record actual AI-assisted work here. Do not add entries for work that did not
occur.

## Tools used

- [Tool name] — [How it was used]

## Usage entries

| Date | Member | Tool | Prompt summary | What the AI produced | What we changed or rejected | How we verified it |
|---|---|---|---|---|---|---|
| 2026-12-31 | AI assistant | Pylance MCP, pytest, Copilot coding tools | Implement BFS, A*, and greedy graph search over equation rules. | `search.py`, zero heuristic, search tests, and architecture documentation. | Removed an unused test import and marked the placeholder heuristic argument unused after Pylance diagnostics. | Full pytest suite: 68 passed; Pylance syntax checks passed. |
| 2026-12-31 | AI assistant | pytest, Copilot coding tools | Implement six-feature heuristic and test it against BFS on 100 seeded equations. | Feature-count heuristic and tests for terminal states, unsolved states, and measured optimality gap. | Per user choice, retained the heuristic and changed the admissibility assertion to measure and lock the seeded gap; updated the search test to inject zero when checking A*/BFS equivalence. | 100 generated equations; 283 path states checked; 84 overestimated states; maximum gap 1. Full suite: 80 passed. |
| 2026-12-31 | AI assistant | pytest, Copilot coding tools | Implement the no-search fixed-order baseline and compare it with A*. | `evaluation/baselines.py`, five equation cases and limit tests in `tests/test_baselines.py`, and architecture documentation. | Added an example where fixed order is longer: `5=x+2` (3 steps) versus A* (2 steps). | Focused baseline tests: 9 passed; full suite: 89 passed. |
| 2026-12-31 | AI assistant | pytest, ripgrep, Copilot coding tools | Implement independent solution-set, step, and result verification. | `verifier.py`, tests for valid/invalid steps, exact substitution, and terminal statuses, plus architecture documentation. | Kept all `solveset` calls in `verifier.py`; rejected float-valued candidates rather than treating approximate arithmetic as exact. | Focused verifier tests: 9 passed; `rg` confirmed `sympy.solveset` is called only in `verifier.py`; full suite: 98 passed. |
| 2026-12-31 | AI assistant | Hypothesis, pytest, Copilot coding tools | Add property-based tests for generated equations with a known solution. | Hypothesis strategy and one combined property covering parsing, A*, verification, and BFS/A* agreement, with notes on shrinking and limitations. | Handles initially solved equations with an empty path; preserves exact rational values when computing the generated right-side constant. | Property test: 1 passed with 100 examples; full suite: 99 passed. |
| 2026-12-31 | AI assistant | pytest, Copilot coding tools | Implement the PEAS tutor agent with verification fallback and injected search. | `agent.py`, explicit not-implemented hint/check dispatch points, agent behavior tests, and architecture documentation. | The agent returns no steps if both A* and BFS results fail independent verification. | Focused agent tests: 8 passed; full suite: 107 passed. |
| 2026-12-31 | AI assistant | pytest, Copilot coding tools | Implement four progressive hint levels and wire them into the tutor agent. | Verified A*-based hints, level clamping, terminal-state messages, agent integration, tests, and architecture documentation. | Hints verify the full search result and retry with BFS before refusing to show any unverified step. | Focused hint/agent tests: 21 passed; full suite: 120 passed. |
| 2026-12-31 | AI assistant | pytest, Copilot coding tools | Implement four MAL-RULES and normalize equation comparisons for diagnosis. | `mal_rules.py`, diagnosis tests, and architecture documentation. | The partial-distribution test uses an unevaluated product because the standard parser simplifies bracket products before diagnosis can inspect them. | Focused MAL-RULE tests: 14 passed; full suite: 134 passed. |
| 2026-12-31 | AI assistant | pytest, Copilot coding tools | Implement equivalence-based student-work checking and connect it to TutorAgent. | `student_checker.py`, common-mistake routing, checker/agent tests, and architecture documentation. | Inferred common partial-distribution errors from the parsed linear coefficient/constant form because parsing can simplify bracket structure. | Focused checker, mal-rule, and agent tests: 30 passed; full suite: 142 passed. |
| 2026-12-31 | AI assistant | pytest, Copilot coding tools | Implement optional Google Gemini rewording for verified steps, with offline fake-client tests and numeric guardrails. | Gemini REST client, environment configuration, fallback explanations, guardrail counter, focused tests, and architecture documentation. | Used Python's standard-library HTTP client so no provider SDK or internet is needed for tests; an injected fake client bypasses environment credentials. | Focused LLM tests: 9 passed, including a changed-number response that was rejected; full suite: 151 passed. |
| 2026-12-31 | AI assistant | pytest, Streamlit AppTest, Copilot coding tools | Implement the argparse CLI and three-tab Streamlit interface for solve, hint, and student-work checking. | CLI argument/output handling, strategy and optional explanation routing through TutorAgent, Streamlit forms and feedback, tests, and architecture documentation. | Kept all tutor operations in TutorAgent and displayed user content with Streamlit's safe text components rather than raw HTML. | CLI, UI, and agent focused tests: 21 passed; full suite: 164 passed. |
| 2026-12-31 | AI assistant | pytest, Python `fractions`, Copilot coding tools | Generate a seeded exact-rational evaluation set and provide comparable A*, BFS, fixed-order, and LLM-only baselines. | 96-problem dataset, common `BaselineResult` interface, check_step validity for every returned transition, temperature-zero Gemini JSON baseline with a git-ignored disk cache, tests, and updated evaluation docs. | LLM steps are reported invalid when malformed or when the independent checker rejects the transition; no answer or step is repaired or fabricated. | Generator and baseline tests: 31 passed; all 90 solvable entries matched their known answers under A* with verified transitions; full suite: 177 passed. |
| 2026-12-31 | AI assistant | pytest, matplotlib, Copilot coding tools | Run four solvers over the dataset and write CSV-derived summary metrics and charts, plus stress edge cases. | Quick/full evaluation runner, exact CSV-based summary, three charts, graceful agent edge-case tests, zero-coefficient parser support, demo script, and documentation. | The `0x` cases were initially rejected because Python tokenization reads them as the start of a hexadecimal literal; the parser now makes the zero multiplication explicit before parsing. | Quick-mode test verifies 60 rows and all output files; full run wrote 384 rows, skipped all 96 LLM-only cases without a key, and measured zero unverified SolveX outputs; edge tests cover 12 cases; full suite: 191 passed. |
| 2026-12-30 | AI assistant | Pylance MCP, pytest, Copilot coding tools | Implement equation state models and classification; add tests. | `state.py`, `tests/test_state.py`, and related architecture documentation. | No proposed implementation was rejected. | Full pytest suite: 10 passed; Pylance syntax checks and diagnostics reported no issues. |
| 2026-12-30 | AI assistant | Pylance MCP, pytest, Copilot coding tools | Implement whitelisted equation parsing, exact decimal handling, and linearity checks. | `parser.py`, `tests/test_parser.py`, and parser architecture documentation. | Removed an incorrect expectation that `xx` must be a foreign variable; implicit multiplication treats it as `x*x`. | Full pytest suite: 25 passed; Pylance syntax checks and diagnostics reported no issues. |
| 2026-12-30 | AI assistant | Pylance MCP, pytest, Copilot coding tools | Implement pure algebra transformation rules and successor generation. | `rules.py`, `tests/test_rules.py`, and rule architecture documentation. | Used SymPy `Integer` values in tests to honor the expression types; prevented term reordering alone from creating combine successors. | Full pytest suite: 47 passed; Pylance diagnostics were clear; source check found no `sympy.solve` or `sympy.solveset` calls in `rules.py`. |
| 2026-12-31 | AI assistant | VS Code problems, pytest, Copilot coding tools | Implement BFS, A*, and greedy graph search over equation rules. | `search.py`, zero heuristic, search tests, and architecture documentation. | Removed an unused test import and marked the placeholder heuristic argument unused after diagnostics. | Full pytest suite: 68 passed; VS Code problems check reported no errors. |

| 2026-12-31 | AI assistant | pytest, SymPy, matplotlib, Copilot coding tools | Implement quadratic equations as a stretch goal with complete real-root-set verification and separate evaluation. | Quadratic equation rules and discriminant state, exact root-set states, independent root comparison, agent and hint support, 20 seeded root-generated problems, separate evaluation metrics, design decision, docs, and tests. | The fixed-order baseline initially cycled between moving quadratic terms and restoring them; `move_term` is now limited to linear equations and the quadratic baseline prioritizes factor/root completion. Root-set answer formatting is handled separately from ordinary equation parsing. | Full suite: 221 passed. Full evaluation wrote 464 rows; A*, BFS, and fixed-order each scored 20/20 quadratic answers with all 39 quadratic transitions valid; all SolveX unverified-output counts were 0. LLM-only was skipped because no API key was configured. |
| 2026-12-31 | AI assistant | pytest, Streamlit AppTest, Copilot coding tools | Add Bayesian Knowledge Tracing for five algebra skills and display mastery in the Streamlit sidebar. | `student_model.py`, hand-calculated consecutive-update tests, skill-focused Check my work observation updates, sidebar progress bars, adaptive weakest-skill recommendation, and docs. | Kept all BKT hyperparameters in one immutable parameter object; the check form explicitly identifies which skill the observed lines exercise so correctness is attributed to the intended skill. | Student-model and app tests: 8 passed; full suite: 227 passed. |
| 2026-12-31 | AI assistant | pytest, Streamlit AppTest, pix2tex documentation, Copilot coding tools | Add optional photo-to-equation-text input with mandatory user confirmation and an honest 5-printed/5-handwritten OCR evaluation harness. | Lazy local pix2tex adapter, staged Streamlit recognition/edit/confirm/solve flow, optional dependency, testable evaluation script, dataset manifest instructions, architecture/design notes, and `not_run` evaluation report. | No privately collected, labeled image corpus was present, so no OCR accuracy is claimed; checkpoint size is undocumented upstream and remains TODO. OCR text reaches TutorAgent only after confirmation and a separate Solve action. | Full suite: 237 passed. OCR evaluator wrote `status: not_run` with `accuracy: null` because `evaluation/ocr_test_images/manifest.json` was unavailable. |
| 2026-12-31 | AI assistant | Repository source and test inspection | Write a complete project README grounded in current implementation and the checked-in evaluation summary. | Replaced the short README with feature descriptions, course-concept evidence links, cross-platform setup, commands, project structure, evaluation excerpts, limitations, and team note. | Left the team section role-based because member names are not recorded in the repository; evaluation values were copied from the committed summary without recomputation. | Documentation-only change; checked each feature against implementation/tests and verified the evaluation excerpt against `evaluation/results/summary.md`. |
| 2026-12-31 | AI assistant | pytest, Copilot coding tools | Remove all language-model code and evaluation baselines from SolveX. | Deleted the LLM client and tests, removed explanation-toggle/CLI wiring, removed the LLM-only baseline/cache code, added greedy evaluation, reran the full evaluation, and updated documentation and the course-concept mapping. | Kept the rule templates as the only explanations and preserved the deterministic solver/verifier pipeline. | Full suite: 219 passed. Full evaluation regenerated results.csv, summary.md, and charts without an LLM baseline. |
| 2026-12-31 | AI assistant | pytest, Copilot coding tools | Add any-single-letter-variable support to the parser and core algebra pipeline. | Added restricted a-z symbol mapping, exact one-variable detection, state.var propagation, variable-aware explanations and output, same-variable student-line checks, varied-variable generation, invariance/property tests, and documentation. | Kept x behavior, rejected multiple variables/uppercase/word-like input, and retained exact truth/falsity messages for variable-free statements. | Full suite: 284 passed. Full evaluation regenerated results.csv, summary.md, and charts from the varied-variable dataset. |

## Corrections and failures

Record AI mistakes that were caught and corrected here.

- An initial test expected `xx=1` to be rejected as a non-`x` variable.
  SymPy's implicit multiplication interprets it as `x*x`, so that expectation
  was removed; input containing an actual other variable, such as `y`, remains
  rejected.
- Initial rule tests passed Python integers into `EquationState` even though
  its fields are SymPy expressions; changed those test values to `sympy.Integer`.
  The first combine rule implementation also treated reordered terms as a
  change; it now emits a successor only when collection reduces the term count.
- Pylance identified an unused rules import in search tests and the intentionally
  unused parameter in the zero heuristic; removed the import and renamed the
  parameter to `_state`.
- The requested feature-count heuristic overestimates BFS-optimal remaining
  steps when one rule resolves multiple counted features. After reporting
  counterexamples, the user chose to keep the heuristic and measure its
  optimality gap rather than claim admissibility.
- Changing the default heuristic made an existing search test's implicit
  zero-heuristic assumption invalid; the test now explicitly injects zero for
  the A*/BFS equivalence check.
- The parser simplifies bracket products, so the partial-distribution
  mal-rule may not recover all original bracket structure from normally parsed
  states. It now also recognizes simple expanded linear forms; the direct
  mal-rule test still uses an unevaluated product to test its structural case.
- An initial inferred partial-distribution candidate was identical to its
  source for coefficient one and falsely diagnosed a valid move. Candidate
  generation now omits unchanged expressions.
- The new edge cases exposed that `0x` could be tokenized as the start of a
  hexadecimal literal. The parser now rewrites a leading zero coefficient as
  `0*x`, allowing `0x=0` and `0x=5` to classify correctly.
- The fixed-order quadratic baseline initially alternated between distributing
  and refactoring a quadratic. It now avoids applying linear-only term moves
  to quadratic expressions and prioritizes factoring or the formula path.
- Quadratic LLM answer normalization initially missed a set written as
  `x = {r1, r2}`; answer parsing now strips the variable assignment before
  canonicalizing the exact rational root set.
- The first incorrect-observation UI expectation mistakenly used the result
  from an incorrect answer after a prior correct update; corrected it to the
  single incorrect update from the initial prior.
