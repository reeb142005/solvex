# SolveX demo script

## Solve a supported equation

Run:

```powershell
python -m solvex.cli solve "3(x-2)=x+4" --strategy astar --stats
```

Show the numbered transitions marked `[verified]`, the final answer, and the
search statistics. Every displayed SolveX step has been checked before output.

## Failure / supported-scope limitation

Run:

```powershell
python -m solvex.cli solve "x^2=4"
```

SolveX should refuse this equation with a friendly message that nonlinear
equations are not supported in v1. It must not guess a solution or show steps.
