# AGENTS.md

## Project Overview

Cookie clicker optimal strategy solver. Finds the fastest purchase order to reach 100 billion cookies from 0, given 12 upgrade lines with known costs and incomes.

## Tech Stack

- **Language**: Python ≥ 3.11
- **Package manager**: [Pixi](https://pixi.sh)
- **Testing**: pytest

## File Map

| File | Purpose |
|------|---------|
| `upgrades.csv` | Upgrade costs and marginal incomes (source data) |
| `src/cookieclicker/model.py` | Game model: CSV loading, state representation, time computation |
| `src/cookieclicker/solver.py` | SA solver (primary) and greedy heuristic (debug fallback) |
| `src/cookieclicker/main.py` | CLI entry point with argparse |
| `tests/test_model.py` | Unit tests for the model layer |
| `pixi.toml` | Pixi project configuration and task definitions |

## How to Run

```bash
# Install dependencies
pixi install
pixi install -e test

# Run the solver (SA by default)
pixi run solve

# Run with greedy method (debug/fast)
PYTHONPATH=src pixi run python -m cookieclicker.main --method greedy

# Run tests
pixi run -e test test
```

## Key Algorithms

### Continuous Model

All time computation uses the continuous approximation: after each purchase the player has exactly 0 cookies, so `total_time = Σ(cost_i / rate_i) + goal / rate_final`.

### Simulated Annealing (SA)

Starts from the greedy solution and applies random moves (Swap, Replace, Insert, Delete) with a geometric cooling schedule. Accepts worse solutions probabilistically to escape local optima. Iterations are configurable via `--iterations` (default 100,000).

### Greedy Heuristic

One-step look-ahead: at each step, buy the upgrade minimizing recoup time (`cost/rate + cost/income`), as long as it beats waiting. Used as SA's starting point and available standalone for quick/debug runs.

## Known Limitations / Future Work

- Only the continuous model is implemented (no discrete tick-by-tick simulation).
- SA quality scales with iteration count; very high counts may be slow.
