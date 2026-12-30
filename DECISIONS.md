# Decisions

This log records important SolveX design decisions and their context. Unknown
details are marked TODO rather than inferred.

## Entry template

- **ID:**
- **Date:**
- **Decision:**
- **Context:**
- **Alternatives considered:**
- **Why we chose this:**
- **Trade-offs:**

## D1 — Python and SymPy

- **ID:** D1
- **Date:** TODO
- **Decision:** Use Python and SymPy for algebra manipulation.
- **Context:** SolveX needs programmatic algebra manipulation.
- **Alternatives considered:** Write our own expression tree; use another
  computer algebra system.
- **Why we chose this:** TODO
- **Trade-offs:** SymPy can be slow and sometimes simplifies expressions in
  unexpected ways.

## D2 — Search over explicit rules

- **ID:** D2
- **Date:** TODO
- **Decision:** Solve by searching over explicit rules instead of calling
  `sympy.solve`.
- **Context:** SolveX must produce explained, verifiable steps while finding
  equation solutions.
- **Alternatives considered:** Call `sympy.solve` and generate steps; use LLM
  answers.
- **Why we chose this:** The course requires search and logic, steps need
  explanations, and we need an independent verifier.
- **Trade-offs:** TODO

## D3 — LLM rewording only

- **ID:** D3
- **Date:** TODO
- **Decision:** Use the LLM only to reword verified steps.
- **Context:** TODO
- **Alternatives considered:** TODO
- **Why we chose this:** TODO
- **Trade-offs:** TODO
