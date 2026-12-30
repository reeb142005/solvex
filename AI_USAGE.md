# AI usage log

Record actual AI-assisted work here. Do not add entries for work that did not
occur.

## Tools used

- [Tool name] — [How it was used]

## Usage entries

| Date | Member | Tool | Prompt summary | What the AI produced | What we changed or rejected | How we verified it |
|---|---|---|---|---|---|---|
| 2026-12-31 | AI assistant | Pylance MCP, pytest, Copilot coding tools | Implement BFS, A*, and greedy graph search over equation rules. | `search.py`, zero heuristic, search tests, and architecture documentation. | Removed an unused test import and marked the placeholder heuristic argument unused after Pylance diagnostics. | Full pytest suite: 68 passed; Pylance syntax checks passed. |
| 2026-12-30 | AI assistant | Pylance MCP, pytest, Copilot coding tools | Implement equation state models and classification; add tests. | `state.py`, `tests/test_state.py`, and related architecture documentation. | No proposed implementation was rejected. | Full pytest suite: 10 passed; Pylance syntax checks and diagnostics reported no issues. |
| 2026-12-30 | AI assistant | Pylance MCP, pytest, Copilot coding tools | Implement whitelisted equation parsing, exact decimal handling, and linearity checks. | `parser.py`, `tests/test_parser.py`, and parser architecture documentation. | Removed an incorrect expectation that `xx` must be a foreign variable; implicit multiplication treats it as `x*x`. | Full pytest suite: 25 passed; Pylance syntax checks and diagnostics reported no issues. |
| 2026-12-30 | AI assistant | Pylance MCP, pytest, Copilot coding tools | Implement pure algebra transformation rules and successor generation. | `rules.py`, `tests/test_rules.py`, and rule architecture documentation. | Used SymPy `Integer` values in tests to honor the expression types; prevented term reordering alone from creating combine successors. | Full pytest suite: 47 passed; Pylance diagnostics were clear; source check found no `sympy.solve` or `sympy.solveset` calls in `rules.py`. |
| 2026-12-31 | AI assistant | VS Code problems, pytest, Copilot coding tools | Implement BFS, A*, and greedy graph search over equation rules. | `search.py`, zero heuristic, search tests, and architecture documentation. | Removed an unused test import and marked the placeholder heuristic argument unused after diagnostics. | Full pytest suite: 68 passed; VS Code problems check reported no errors. |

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
