# Architecture

`src/solvex/state.py` contains the immutable equation and step models used by
the solver. `EquationState` retains the left and right expressions and solving
variable; structural equality and hashing use their SymPy representations so
search can distinguish differently written states in its visited set. Its
`as_eq()` method produces an unevaluated equality.

`Step` records the rule, explanation, justification, and before/after states.
`classify()` identifies solved equations, contradictions, identities, and
equations that still need solving.
