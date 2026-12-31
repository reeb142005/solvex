# SolveX

Project status: SolveX currently solves linear equations in one variable, where the variable can be any single letter. We are still working to improve it, and the latest version is always on our GitHub repository: https://github.com/reeb142005/solvex.git
The first deterministic calculus domain is differentiation of common
expressions. It does not claim to cover every possible mathematical subject.

SolveX is a Python algebra tutor for supported equations in one variable. It
searches explicit algebra transformation rules, then independently verifies
the proposed steps and final result before showing them. Use it through the
Streamlit app or command-line interface; the core tutor does not require an
API key.

## The problem we solve

Answer-only maths apps can show a wrong answer or give no explanation a
student can follow. SolveX addresses this by showing a sequence of algebra
steps and checking each transformation against the equation's real solution
set before treating it as valid. It also checks the final answer against the
original equation.

## Features

- **Solve:** Work through supported linear equations and quadratic equations
  in one lowercase letter variable. The solver offers A*, breadth-first search
  (BFS), and greedy search;
  quadratic answers retain the complete set of real roots.
- **Hint:** Reveal a verified solution progressively, from a next-move goal to
  a complete solution.
- **Check my work:** Check student lines for equivalence to the preceding
  equation, report the first invalid line, diagnose several common algebra
  mistakes, and verify a completed answer against the original equation.
- **Independent verification:** Check each displayed transformation and the
  final classification before presenting a Solve result. Unverified Solve
  steps are discarded; the agent retries with BFS if its first search result
  fails verification.
- **Skill mastery:** Check-my-work observations update Bayesian Knowledge
  Tracing estimates for algebra skills, shown in the Streamlit sidebar.
- **Manual input:** Type an equation directly in the Streamlit text box or CLI.
- **Optional photo input:** Local pix2tex recognizes formula text only. Review
  or edit the candidate text, explicitly copy it into the equation field, and
  press Solve separately before it is parsed.
- **Differentiation:** The Differentiate tab accepts text or a picture and
  supports common derivatives such as powers, sums, products, quotients,
  trigonometric functions, exponentials, and logarithms. The deterministic
  calculus pipeline verifies each derivative rule step. Whole-question pictures
  use local EasyOCR; formula pictures use local pix2tex. Both OCR paths show
  editable text before differentiation.

## Course concepts in the code

| Course concept | Implementation | Test or evidence |
|---|---|---|
| Agents / PEAS | [`src/solvex/agent.py`](src/solvex/agent.py) | [`tests/test_agent.py`](tests/test_agent.py) |
| Uninformed and informed search | [`src/solvex/search.py`](src/solvex/search.py), [`src/solvex/heuristic.py`](src/solvex/heuristic.py) | [`tests/test_search.py`](tests/test_search.py), [`tests/test_heuristic.py`](tests/test_heuristic.py) |
| Logic and knowledge representation | [`src/solvex/state.py`](src/solvex/state.py), [`src/solvex/rules.py`](src/solvex/rules.py), [`src/solvex/verifier.py`](src/solvex/verifier.py) | [`tests/test_state.py`](tests/test_state.py), [`tests/test_rules.py`](tests/test_rules.py), [`tests/test_verifier.py`](tests/test_verifier.py) |
| Deterministic calculus differentiation | [`src/solvex/calculus.py`](src/solvex/calculus.py) | [`tests/test_calculus.py`](tests/test_calculus.py) |

## Technology stack

- **Python** for the application, solver, CLI, and evaluation tools. The
  repository guidance targets Python 3.10 or newer.
- **SymPy** for symbolic expression operations and exact rational algebra.
- **Streamlit** for the interactive app.
- **Matplotlib** for evaluation charts.
- **pix2tex** as an optional local formula OCR dependency.
- **EasyOCR** for local whole-question text recognition.
- **pytest** and **Hypothesis** for tests.

## Installation

Use Python 3.10 or newer. From the repository root, create a virtual
environment and install the project and its dependencies.

### Windows (PowerShell)

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e . -r requirements.txt
```

### macOS or Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e . -r requirements.txt
```

Photo recognition is optional. Install it separately with
`python -m pip install -e ".[ocr]"`. pix2tex brings additional PyTorch/model
dependencies and downloads its model checkpoint when needed; setup can be
platform-dependent.

## Run SolveX

### Command-line interface

```sh
python -m solvex.cli solve "3(x-2)=x+4" --strategy astar --stats
python -m solvex.cli hint "2x+3=11" --level 2
python -m solvex.cli check "2x+3=11" --line "2x=8" --line "x=4"
python -m solvex.cli check "2x+3=11" --file work.txt
```

The `solve` strategy can be `astar`, `bfs`, or `greedy`. The check command
accepts repeated `--line` values or a text file with one equation per line.

### Streamlit app

```sh
python -m streamlit run app.py
```

### Tests

```sh
python -m pytest
```

### Evaluation

Run the full baseline evaluation or a smaller smoke run:

```sh
python -m evaluation.run_eval
python -m evaluation.run_eval --quick
```

The optional photo-OCR evaluator is `python -m evaluation.ocr_eval`. It expects
five team-collected printed equation images and five handwritten images plus
their ground-truth manifest under `evaluation/ocr_test_images/`. Without that
dataset, it writes a `not_run` report rather than claiming an accuracy.

## Evaluation results

The checked-in [evaluation summary](evaluation/results/summary.md) reports
evaluation date **2026-12-31**, Python **3.14.6**, and dataset seed **42**.
The following entries are copied from that summary;
they are a selection, not recalculated aggregates.

| Solver | Difficulty | Final-answer accuracy | Step validity rate | Average steps | Nodes expanded (avg) | Average time (ms) | Unverified outputs shown |
|---|---|---:|---:|---:|---:|---:|---:|
| astar | easy | 30/30 (100.0%) | 30/30 (100.0%) | 1.00 | 1.00 | 6.83 | 0 |
| astar | hard | 30/30 (100.0%) | 90/90 (100.0%) | 3.00 | 7.30 | 66.42 | 0 |
| astar | quadratic | 20/20 (100.0%) | 39/39 (100.0%) | 1.95 | 1.95 | 14.77 | 0 |
| bfs | hard | 30/30 (100.0%) | 90/90 (100.0%) | 3.00 | 9.40 | 42.64 | 0 |
| greedy | hard | 30/30 (100.0%) | 119/119 (100.0%) | 3.97 | 3.97 | 28.42 | 0 |
| fixed_order | hard | 30/30 (100.0%) | 119/119 (100.0%) | 3.97 | n/a | 9.36 | 0 |
| astar | special | 6/6 (100.0%) | n/a | 0.00 | 0.00 | 1.01 | 0 |

Charts generated from the same evaluation data:

- [Accuracy by difficulty](evaluation/results/accuracy_by_difficulty.png)
- [A*, BFS, and greedy expanded nodes](evaluation/results/nodes_expanded_astar_vs_bfs.png)
- [Step validity by solver](evaluation/results/step_validity_by_solver.png)

## Project structure

```text
app.py                      Streamlit user interface
src/solvex/                 Solver, rules, verifier, agent, CLI, and optional integrations
data/problems.json          Seeded generated evaluation problems
evaluation/                 Problem generation, baselines, and evaluation runners
evaluation/results/         CSV, summary, and evaluation charts
evaluation/ocr_test_images/ Instructions for the optional OCR test corpus
tests/                      Automated unit, property, and app tests
docs/                       Product specification, architecture, and demo script
DECISIONS.md                Design decisions and known trade-offs
AI_USAGE.md                 AI-assisted work log
```

## Limitations

- The parser whitelists supported equation syntax and the tutor is limited to
  polynomial equations in one lowercase letter variable of degree at most two.
  Inequalities, systems of
  equations, word problems, and higher-degree polynomials are unsupported.
- Quadratic solutions are real roots; equations with no real roots are
  reported as having no real solution.
- The search heuristic is not guaranteed to be admissible, so A* is not
  guaranteed to return a shortest transformation path.
- Check-my-work diagnoses cover common mistakes, not every possible error.
  Parsing can simplify bracket structure, which may limit recognition of some
  partial-distribution mistakes.
- OCR is optional, may return LaTeX-like text that needs editing, and has not
  been measured on the required local image set. pix2tex installation and
  checkpoint downloads may require additional setup.
- Calculus differentiation currently covers common powers, sums, products,
  quotients, trigonometric, exponential, and logarithmic expressions. It does
  not cover every possible mathematical subject or every symbol.

## Team

SolveX is a course-project team repository. Individual team member names are
not recorded in the repository.