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

## D4 — Quadratic solution-set states

- **ID:** D4
- **Date:** 2026-12-31
- **Decision:** Preserve quadratic equations as equation states, then represent
  terminal results with `solutions: tuple[Expr, ...] | None`: `None` for an
  ordinary equation, an empty tuple for no real roots, and one or two exact
  roots for a solved quadratic. Store the discriminant value on a separate
  intermediate state before applying the quadratic formula.
- **Context:** The linear state model could hold only a single `x = value`
  equation, which would lose one root for quadratics and could not show the
  discriminant decision explicitly.
- **Alternatives considered:** Split two-root equations into separate search
  branches; return a separate result object outside the search path; make the
  formula and discriminant one indivisible rule.
- **Why we chose this:** A finite root-set terminal state lets the existing
  graph search terminate on a complete answer. The independent verifier
  compares that proposed set with `solveset` on the original equation. A
  separate discriminant state makes the positive/zero/negative case a visible,
  verifiable step.
- **Trade-offs:** A root-set state is metadata rather than a normal equation
  that can be re-parsed from text; the display and evaluation layers therefore
  format it explicitly. The extra discriminant state adds one step to the
  quadratic-formula route. Integer factorization is preferred when applicable;
  otherwise exact radicals are retained.
