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
| `src/cookieclicker/solver.py` | DP solver (exact, with pruning) and greedy heuristic fallback |
| `src/cookieclicker/main.py` | CLI entry point with argparse |
| `tests/test_model.py` | Unit tests for the model layer |
| `pixi.toml` | Pixi project configuration and task definitions |

## How to Run

```bash
# Install dependencies
pixi install
pixi install -e test

# Run the solver (DP by default)
pixi run solve

# Run with greedy method
PYTHONPATH=src pixi run python -m cookieclicker.main --method greedy

# Run tests
pixi run -e test test
```

## Key Algorithms

### Continuous Model

All time computation uses the continuous approximation: after each purchase the player has exactly 0 cookies, so `total_time = Σ(cost_i / rate_i) + goal / rate_final`.

### Exact DP

The solver uses top-down DP with memoization. State = tuple of 12 upgrade levels. Three pruning strategies keep the explored state space tiny (~157 states for the full problem):

1. **Dominance pruning**: Skip any upgrade costing more with less income than another available upgrade.
2. **Break-even filter**: Skip upgrades that can't pay for themselves before the game ends.
3. **Local B&B**: Skip if `buy_time + goal/(rate+income) ≥ best_remaining`.

### Greedy Heuristic

One-step look-ahead: at each step, buy the upgrade minimizing `cost/rate + goal/(rate+income)`, as long as it beats waiting.

## Known Limitations / Future Work

- Only the continuous model is implemented (no discrete tick-by-tick simulation).
- The DP stores full sequences in the memo, which uses more memory than necessary (but is fine for the ~157 states explored).
- No simulated annealing or other metaheuristic solvers (DP turned out to be fast enough).
