# Cookie Clicker Optimal Strategy Solver

Find the fastest strategy to reach 100 billion cookies in a cookie-clicker-style minigame.

## The Problem

The game has 12 upgrade lines (Click + 11 regular upgrades). Each upgrade level costs cookies and permanently increases cookies-per-second (CPS). The goal is to find the optimal purchase order to minimize total time to 100 billion cookies in hand.

Key mechanics:
- **Click upgrade**: exponential income and cost growth (cost grows faster than income)
- **Regular upgrades**: constant marginal income per level, approximately quadratic cost growth
- **Cookies are spent** when buying upgrades

## Quick Start

```bash
# Install
pixi install

# Solve (exact DP — finds optimum in <1 second)
pixi run solve
```

## Results

The optimal strategy buys 139 upgrades and reaches 100 billion cookies in **31 minutes 14.5 seconds** (continuous model). The DP solver explores only ~157 states thanks to aggressive pruning.

## Algorithm

Uses **exact dynamic programming** with memoization. The continuous model simplifies the problem: after each purchase the player has 0 cookies, so total time is `Σ(cost/rate) + goal/final_rate`.

Three pruning strategies keep the search space tiny:
1. **Dominance**: skip upgrades costing ≥ another with ≤ income
2. **Break-even**: skip if upgrade can't recoup its cost before the game ends
3. **Branch-and-bound**: skip if lower bound on remaining time ≥ best known

## Usage

```bash
# Default: DP solver, 100B goal
pixi run solve

# Greedy heuristic (faster, not optimal)
PYTHONPATH=src pixi run python -m cookieclicker.main --method greedy

# Custom goal
PYTHONPATH=src pixi run python -m cookieclicker.main --goal 1000000000

# Brief output (no strategy table)
PYTHONPATH=src pixi run python -m cookieclicker.main --brief

# Run tests
pixi install -e test
pixi run -e test test
```

## Project Structure

```
├── upgrades.csv              # Upgrade data (costs and incomes)
├── src/cookieclicker/
│   ├── model.py              # Game model and time computation
│   ├── solver.py             # DP solver + greedy heuristic
│   └── main.py               # CLI entry point
├── tests/test_model.py       # Unit tests
├── pixi.toml                 # Project configuration
├── AGENTS.md                 # Developer/agent documentation
└── README.md                 # This file
```
