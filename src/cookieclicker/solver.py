"""Solvers for the cookie clicker optimization problem.

Primary solver: Simulated Annealing (SA).
Alternative: greedy heuristic (fast, useful for debugging).
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from cookieclicker.model import (
    GOAL,
    GameData,
    available_upgrades,
    compute_time,
    get_rate,
)


@dataclass
class SolveResult:
    """Result from a solver."""
    sequence: list[int]      # upgrade indices in purchase order
    total_time: float        # total time in seconds
    states_explored: int     # iterations run (SA) or 0 (greedy)
    wall_time: float         # wall-clock time for the solve



def greedy_solve(
    data: GameData,
    goal: float = GOAL,
    verbose: bool = True,
) -> SolveResult:
    """Greedy heuristic solver.

    At each step, considers all available upgrades and picks the one
    that minimizes the estimated total remaining time (one-step look-ahead).

    For each candidate upgrade (cost c, income i) at current rate r:
        time_if_buy = c/r + goal/(r+i)
        time_if_skip = goal/r

    Buy the upgrade minimizing time_if_buy, as long as it's better than
    skipping (time_if_buy < time_if_skip).
    """
    start_wall = time.time()

    levels = list(data.initial_levels())
    rate = get_rate(tuple(levels), data)
    sequence: list[int] = []

    while True:
        candidates = available_upgrades(tuple(levels), data)

        time_if_skip = goal / rate if rate > 0 else float("inf")
        best_time = time_if_skip

        best_candidate = None
        best_recoup = float('inf')

        for upgrade_idx, cost, income in candidates:
            # Break-even check
            if cost * (rate + income) >= goal * income:
                continue

            # Heuristic: Minimize Time-to-Recoup (Time to buy + Time to recover cost)
            recoup_time = cost / rate + cost / income

            if recoup_time < best_recoup:
                best_recoup = recoup_time
                best_candidate = (upgrade_idx, cost, income)

        if best_candidate is None:
            break

        upgrade_idx, cost, income = best_candidate

        # We can update best_time (total time to goal) for reporting/validating
        # best_time = cost/rate + goal/(rate+income)
        # But we commit to the purchase based on recoup.

        sequence.append(upgrade_idx)
        levels[upgrade_idx] += 1
        rate += income

    total_time = compute_time(sequence, data, goal)
    wall_time = time.time() - start_wall

    if verbose:
        print(f"Greedy complete in {wall_time:.4f}s")

    return SolveResult(
        sequence=sequence,
        total_time=total_time,
        states_explored=0,
        wall_time=wall_time,
    )

def sa_solve(
    data: GameData,
    goal: float = GOAL,
    iterations: int = 100_000,
    verbose: bool = True,
) -> SolveResult:
    """Simulated Annealing solver.

    Starts with the Greedy sequence and performs random moves to minimize total time.
    """
    import random
    import math

    start_wall = time.time()

    # Start with Greedy solution
    greedy_res = greedy_solve(data, goal, verbose=False)
    current_sequence = list(greedy_res.sequence)
    current_time = greedy_res.total_time

    best_sequence = list(current_sequence)
    best_time = current_time

    max_levels = data.max_levels
    num_upgrades = data.num_upgrades
    initial_levels = data.initial_levels()

    def get_counts(seq):
        counts = list(initial_levels)
        for x in seq:
            counts[x] += 1
        return counts

    current_counts = get_counts(current_sequence)

    # Cooling schedule
    t_start = 1.0
    t_end = 0.001

    for i in range(iterations):
        # Progress logging
        if verbose and i % 10000 == 0 and i > 0:
             print(f"  Iteration {i:,}/{iterations:,}, Best: {best_time:.2f}s")

        temp = t_start * (t_end / t_start) ** (i / iterations)

        # Propose a move
        new_sequence = list(current_sequence)
        new_counts = list(current_counts)
        move_type = random.random()

        valid_move = False
        if move_type < 0.4:  # Swap
            if len(new_sequence) >= 2:
                idx1, idx2 = random.sample(range(len(new_sequence)), 2)
                new_sequence[idx1], new_sequence[idx2] = new_sequence[idx2], new_sequence[idx1]
                valid_move = True
        elif move_type < 0.7:  # Replace
            if len(new_sequence) > 0:
                pos = random.randrange(len(new_sequence))
                old_up = new_sequence[pos]
                new_up = random.randrange(num_upgrades)
                if new_counts[new_up] < max_levels[new_up]:
                    new_sequence[pos] = new_up
                    new_counts[old_up] -= 1
                    new_counts[new_up] += 1
                    valid_move = True
        elif move_type < 0.85:  # Insert
            new_up = random.randrange(num_upgrades)
            if new_counts[new_up] < max_levels[new_up]:
                pos = random.randint(0, len(new_sequence))
                new_sequence.insert(pos, new_up)
                new_counts[new_up] += 1
                valid_move = True
        else:  # Delete
            if len(new_sequence) > 0:
                pos = random.randrange(len(new_sequence))
                old_up = new_sequence[pos]
                new_sequence.pop(pos)
                new_counts[old_up] -= 1
                valid_move = True

        if not valid_move:
            continue

        # Evaluate
        new_time = compute_time(new_sequence, data, goal)

        # Acceptance
        delta = new_time - current_time
        if delta < 0 or (temp > 1e-9 and random.random() < math.exp(-delta / temp)):
            current_sequence = new_sequence
            current_time = new_time
            current_counts = new_counts

            if current_time < best_time - 1e-7:
                best_time = current_time
                best_sequence = list(current_sequence)
                if verbose:
                    print(f"  Iteration {i}: New best time {best_time:.2f}s")

    wall_time = time.time() - start_wall
    if verbose:
        print(f"SA complete: {iterations} iterations in {wall_time:.2f}s")

    return SolveResult(
        sequence=best_sequence,
        total_time=best_time,
        states_explored=iterations,
        wall_time=wall_time,
    )
