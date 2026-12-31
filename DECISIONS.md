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
- **Alternatives considered:** Call `sympy.solve` and generate steps; use a
  model-generated answer.
- **Why we chose this:** The course requires search and logic, steps need
  explanations, and we need an independent verifier.
- **Trade-offs:** TODO

## D3 — Remove the language-model component

- **ID:** D3
- **Date:** TODO
- **Decision:** Remove the language-model component. It had been used only to
  reword already-verified step explanations.
- **Context:** The component made the app unstable and added no required
  capability. Rule templates already provide the explanations shown to users.
- **Alternatives considered:** Keep an optional reworder; use a model for
  solving or hint generation; use a model for photo OCR.
- **Why we chose this:** The core tutor already uses deterministic rules,
  search, and independent verification. Removing the model eliminates API,
  network, key, quota, and response-format failure paths without changing the
  verified algebra pipeline.
- **Trade-offs:** Explanations are limited to the stored rule templates and
  cannot be stylistically reworded by a model. The local pix2tex photo OCR
  remains a separate optional component and is not a language-model solver.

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

## D5 — Optional image-to-text recognition

- **ID:** D5
- **Date:** 2026-12-31
- **Decision:** Use local pix2tex only to propose formula text. Show the text in
  an editable field, require an explicit confirmation to copy it into the
  equation field, and require a separate Solve action before it reaches
  parsing or the whitelist.
- **Context:** Photo input can reduce typing, but recognition mistakes must
  not silently become equations or influence an answer.
- **Alternatives considered:** Send images to a cloud vision service; attempt
  to parse or solve directly from the image.
- **Why we chose this:** Local OCR has no answer-generation role and needs no
  API key. The staged UI keeps equation parsing and solving behind the
  existing text input and explicit user action.
- **Trade-offs:** pix2tex is an optional dependency with substantial
  PyTorch/model installation requirements that may need platform-specific
  setup. Its checkpoints download automatically; the upstream README does
  not state their size, and the checkpoint size was not measured here (TODO).
  Recognition returns LaTeX-like text that may need editing into SolveX's
  supported syntax. Handwriting accuracy is unknown and must not be assumed.
  No ten-image, team-collected corpus was available for this change, so the
  evaluation reports `not_run` and makes no accuracy claim.

## D6 — Any lowercase single-letter variable

- **ID:** D6
- **Date:** 2026-12-31
- **Decision:** Detect one lowercase letter variable automatically and store it
  on `EquationState.var`. A parser input must contain exactly one distinct
  lowercase letter symbol. The default `Symbol("x")` remains only for states
  constructed directly by tests or code that does not parse text.
- **Context:** The original parser and rule text assumed `x`. The requested
  upgrade must preserve x behavior while accepting y, z, a, t, m, and other
  lowercase single-letter variables.
- **Alternatives considered:** Keep a fixed x-only parser; accept multi-letter
  names; allow any letter case.
- **Why we chose this:** A restricted local_dict mapping a-z to
  `sympy.Symbol(letter)` prevents SymPy built-in names from being selected.
  Lowercase-only syntax keeps the whitelist small and makes exactly-one
  variable detection explicit. A variable-free statement is classified by
  exact truth/falsity instead of being guessed as an equation.
- **Trade-offs:** Words such as `sin` or `lambda` split into several letters
  and are rejected as multiple variables. Uppercase letters are rejected.
  Multi-letter variable names are out of scope.

## D7 — Deterministic calculus derivatives

- **ID:** D7
- **Date:** 2026-12-31
- **Decision:** Add a separate deterministic calculus module for common
  derivatives. Keep the equation solver and verifier unchanged.
- **Context:** The first requested non-equation domain is calculus
  differentiation. A general-purpose “all maths” engine is not a finite
  verifiable scope.
- **Alternatives considered:** Use a language model for arbitrary maths;
  call an unrestricted SymPy solve function; add every mathematical domain at
  once.
- **Why we chose this:** The deterministic module uses restricted parsing,
  exact SymPy differentiation, and independent exact comparison for each
  derivative rule step. It preserves the no-LLM architecture and the existing
  equation pipeline.
- **Trade-offs:** The initial calculus scope covers common power, sum,
  product, quotient, trigonometric, exponential, and logarithmic expressions.
  It does not cover every symbol or every mathematical subject.
