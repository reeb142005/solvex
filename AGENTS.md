# Instructions for AI coding agents

## Project summary

SolveX is a verified, step-by-step algebra tutor. It solves supported linear
and quadratic equations with its own transformation rules and search, checks
each step and the complete quadratic root set, and can provide hints or
diagnose a student's work. A Bayesian Knowledge Tracing model estimates
mastery for transformation skills. An optional LLM may only reword steps
after verification.

## Repository structure

- `app.py` — Streamlit application entry point.
- `data/` — Data and generated inputs.
- `docs/SPEC.md` — Product scope, modes, acceptance cases, and evaluation plan.
- `docs/architecture.md` — Architecture overview.
- `docs/diagrams/` — Architecture diagrams.
- `evaluation/baselines.py` — Evaluation baseline solvers.
- `evaluation/generate_problems.py` — Evaluation problem generation.
- `evaluation/run_eval.py` — Evaluation runner.
- `evaluation/ocr_eval.py` — Optional OCR evaluation on a local image corpus.
- `src/solvex/__init__.py` — Python package initialization.
- `src/solvex/agent.py` — Tutor-agent orchestration.
- `src/solvex/cli.py` — Command-line entry point.
- `src/solvex/heuristic.py` — Search heuristics.
- `src/solvex/hints.py` — Hint generation.
- `src/solvex/llm.py` — Optional language-model integration.
- `src/solvex/ocr.py` — Optional local equation-image text recognition.
- `src/solvex/mal_rules.py` — Common incorrect rules for mistake diagnosis.
- `src/solvex/parser.py` — Input parsing and validation.
- `src/solvex/rules.py` — Algebra transformation rules.
- `src/solvex/search.py` — Search over transformation sequences.
- `src/solvex/state.py` — Solver and session state models.
- `src/solvex/student_checker.py` — Student-work checking and feedback.
- `src/solvex/student_model.py` — Bayesian skill-mastery estimates.
- `src/solvex/verifier.py` — Independent verification of transformations and results.
- `tests/` — Automated tests.
- `AI_USAGE.md` — Record of AI-assisted work.
- `pyproject.toml` — Build and package metadata.
- `requirements.txt` — Runtime and development dependencies.

## Commands

Run these from the repository root with Python 3.10 or newer:

```powershell
# Install the package and dependencies
python -m pip install -e . -r requirements.txt

# Run tests
python -m pytest

# Run the CLI
python -m solvex.cli

# Run the Streamlit app
python -m streamlit run app.py

# Run the evaluation
python -m evaluation.run_eval

# Evaluate optional OCR on the locally collected 10-image corpus
python -m evaluation.ocr_eval
```

Keep these entry points and commands in sync when implementation changes.
Do not report a command as passing unless it has actually run successfully.

## Coding conventions

- Target Python 3.10+ and use type hints for functions and data structures.
  The current package metadata says Python 3.9+; reconcile it with this target
  when changing packaging metadata.
- Write short docstrings that state a function or module's purpose.
- Keep functions in `rules.py` and `verifier.py` pure: no I/O or hidden
  mutation.
- Use dataclasses for solver states and result values.
- Do not use `print()` in library code; return values or use the project's
  logging/output boundary.
- Represent numeric values with exact `sympy.Rational` values. Never use
  floats for equation parsing, transformations, verification, or results.
- Add a focused test for every new function.

## Hard constraints

1. The solving path must not call `sympy.solve` or any LLM. Solve equations
   using SolveX's own rules and search.
2. `verifier.py` is the only module allowed to call `sympy.solveset` as an
   independent solution oracle.
3. LLM output may only reword already-verified steps; it must never choose,
   derive, or alter the answer or an unverified transformation.
4. Never commit secrets, credentials, or `.env` files. Keep only safe examples
   such as `.env.example` in version control.
5. Every new function needs a test.

## Definition of done

For every task, run the relevant tests and confirm they pass, update directly
related documentation, and add an entry to `AI_USAGE.md`. If tests cannot be
run, state why and do not claim they passed.
