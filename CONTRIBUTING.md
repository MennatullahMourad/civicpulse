# Contributing

## Setup

Python 3.11, from the repository root:

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows; on macOS / Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest
```

## Workflow

1. Start from an up-to-date `main`: `git checkout main` then `git pull`.
2. Create a branch named after the change, e.g. `feature/intake` or `fix/simulation-indent`.
3. Make the change with its tests, and run `python -m pytest`.
4. Push the branch and open a Pull Request into `main`. Reference the issue (`Closes #12`) and fill in the template.
5. A PR is merged once CI passes and it has been reviewed. Do not push to `main` directly.

## Shared contracts

These files are used by every other module:

- `civicpulse/models.py`
- `civicpulse/evaluation.py`
- `civicpulse/environment.py`
- `civicpulse/config.py`
- `civicpulse/solvers/base.py`

A change to any of them is discussed first and needs a review from the owners in `.github/CODEOWNERS`.

## Code conventions

- Keep the documented signature of every function; open an issue before changing one.
- Times are minutes and locations are `(lat, lon)`.
- No constants inside the code: every tunable number lives in `config.py`.
- Every solver is evaluated only through `evaluation.evaluate`, so comparisons stay fair.
- Every new function has a test in `tests/`; results that depend on randomness take a seed.

## Experiments

Experiment results are committed in `experiments/results/`. When a change affects them, re-run the scripts (see the README) and commit the new CSV files and plots together with the change.

## Reporting a problem

Open an issue with the Bug template: what happened, what was expected, and how to reproduce it.
