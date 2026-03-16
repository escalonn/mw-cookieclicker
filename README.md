# Cookie Clicker Optimal Strategy Solver

Find the fastest strategy to reach 100 billion cookies in a cookie-clicker-style minigame from Miliastra Wonderland.

The project was in large part an exercise in learning Antigravity and working with the Claude and Gemini models.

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

# Solve
pixi run solve
```

## Algorithm

Uses **Simulated Annealing** seeded from a greedy solution. The continuous model simplifies time computation: after each purchase the player has 0 cookies, so total time is `Σ(cost/rate) + goal/final_rate`.

SA explores the space of purchase sequences by applying random moves (swap, replace, insert, delete) with a geometric cooling schedule, accepting worse solutions probabilistically to escape local optima.

## Usage

```bash
# Default: SA solver, 100B goal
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
│   ├── solver.py             # SA solver + greedy heuristic
│   └── main.py               # CLI entry point
├── tests/test_model.py       # Unit tests
├── pixi.toml                 # Project configuration
├── AGENTS.md                 # Developer/agent documentation
└── README.md                 # This file
```
