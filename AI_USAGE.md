# AI usage log

Record actual AI-assisted work here. Do not add entries for work that did not
occur.

## Tools used

- [Tool name] — [How it was used]

## Usage entries

| Date | Member | Tool | Prompt summary | What the AI produced | What we changed or rejected | How we verified it |
|---|---|---|---|---|---|---|
| 2026-12-30 | AI assistant | Pylance MCP, pytest, Copilot coding tools | Implement equation state models and classification; add tests. | `state.py`, `tests/test_state.py`, and related architecture documentation. | No proposed implementation was rejected. | Full pytest suite: 10 passed; Pylance syntax checks and diagnostics reported no issues. |
| 2026-12-30 | AI assistant | Pylance MCP, pytest, Copilot coding tools | Implement whitelisted equation parsing, exact decimal handling, and linearity checks. | `parser.py`, `tests/test_parser.py`, and parser architecture documentation. | Removed an incorrect expectation that `xx` must be a foreign variable; implicit multiplication treats it as `x*x`. | Full pytest suite: 25 passed; Pylance syntax checks and diagnostics reported no issues. |

## Corrections and failures

Record AI mistakes that were caught and corrected here.

- An initial test expected `xx=1` to be rejected as a non-`x` variable.
  SymPy's implicit multiplication interprets it as `x*x`, so that expectation
  was removed; input containing an actual other variable, such as `y`, remains
  rejected.
