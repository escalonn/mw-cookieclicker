"""Solvers for the cookie clicker optimization problem.

Primary solver: exact DP with memoization and pruning.
Fallback: greedy heuristic.
"""

from __future__ import annotations

import sys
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
    states_explored: int     # number of DP states explored
    wall_time: float         # wall-clock time for the solve


def dominance_prune(
    candidates: list[tuple[int, int, int]],
) -> list[tuple[int, int, int]]:
    """Remove dominated upgrades from a candidate list.

    An upgrade is dominated if another upgrade costs <= and provides
    income >=. In that case, the dominating upgrade is strictly better
    (or equal) at every decision point.

    Args:
        candidates: List of (upgrade_idx, cost, income).

    Returns:
        Filtered list with dominated upgrades removed.
    """
    if len(candidates) <= 1:
        return candidates

    # Sort by cost ascending, then income descending
    sorted_cands = sorted(candidates, key=lambda x: (x[1], -x[2]))

    result = []
    for idx, cost, income in sorted_cands:
        # This candidate is dominated if any already-accepted candidate
        # has cost <= this cost AND income >= this income
        dominated = False
        for _, kept_cost, kept_income in result:
            if kept_cost <= cost and kept_income >= income:
                dominated = True
                break
        if not dominated:
            result.append((idx, cost, income))

    return result


def dp_solve(
    data: GameData,
    goal: float = GOAL,
    verbose: bool = True,
) -> SolveResult:
    """Exact DP solver with memoization and pruning.

    Uses a top-down recursive approach with:
    - Dominance pruning of available upgrades
    - Break-even filtering (skip upgrades that can't pay for themselves)
    - Local branch-and-bound (skip if buy_time + lower_bound >= best_remaining)

    The state is a tuple of upgrade levels. In the continuous model,
    after each purchase the player has 0 cookies, so the state fully
    determines the optimal remaining time.

    Returns:
        SolveResult with the optimal strategy.
    """
    start_wall = time.time()

    initial_levels = data.initial_levels()

    # memo[levels] = (min_remaining_time, best_sequence_from_here)
    memo: dict[tuple[int, ...], tuple[float, list[int]]] = {}
    states_explored = 0

    # Precompute rate cache to avoid repeated summation
    rate_cache: dict[tuple[int, ...], int] = {}

    def cached_rate(levels: tuple[int, ...]) -> int:
        if levels not in rate_cache:
            rate_cache[levels] = get_rate(levels, data)
        return rate_cache[levels]

    def solve(levels: tuple[int, ...]) -> tuple[float, list[int]]:
        """Return (min_remaining_time_from_this_state, best_sequence)."""
        nonlocal states_explored

        if levels in memo:
            return memo[levels]

        states_explored += 1
        if verbose and states_explored % 500_000 == 0:
            elapsed = time.time() - start_wall
            print(
                f"  States explored: {states_explored:,}, "
                f"memo size: {len(memo):,}, "
                f"elapsed: {elapsed:.1f}s"
            )

        rate = cached_rate(levels)

        # Option 0: just wait (buy nothing more)
        best_remaining = goal / rate if rate > 0 else float("inf")
        best_seq: list[int] = []

        # Get available upgrades and apply dominance pruning
        candidates = available_upgrades(levels, data)
        candidates = dominance_prune(candidates)

        for upgrade_idx, cost, income in candidates:
            # Break-even filter: only buy if it pays for itself
            # Condition: cost < goal * income / (rate + income)
            if cost * (rate + income) >= goal * income:
                continue

            buy_time = cost / rate

            # Local B&B: lower bound on time after buying is
            # goal / (rate + income). If buy_time + that >= our
            # current best, skip.
            if buy_time + goal / (rate + income) >= best_remaining:
                continue

            # Recurse
            new_levels = list(levels)
            new_levels[upgrade_idx] = levels[upgrade_idx] + 1
            new_levels_tuple = tuple(new_levels)

            sub_remaining, sub_seq = solve(new_levels_tuple)

            total_remaining = buy_time + sub_remaining
            if total_remaining < best_remaining:
                best_remaining = total_remaining
                best_seq = [upgrade_idx] + sub_seq

        memo[levels] = (best_remaining, best_seq)
        return best_remaining, best_seq

    remaining_time, sequence = solve(initial_levels)
    wall_time = time.time() - start_wall

    if verbose:
        print(f"DP complete: {states_explored:,} states in {wall_time:.2f}s")

    return SolveResult(
        sequence=sequence,
        total_time=remaining_time,
        states_explored=states_explored,
        wall_time=wall_time,
    )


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
        candidates = dominance_prune(candidates)

        time_if_skip = goal / rate if rate > 0 else float("inf")
        best_time = time_if_skip
        best_upgrade = None

        for upgrade_idx, cost, income in candidates:
            # Break-even check
            if cost >= goal * income / (rate + income):
                continue

            time_if_buy = cost / rate + goal / (rate + income)
            if time_if_buy < best_time:
                best_time = time_if_buy
                best_upgrade = (upgrade_idx, cost, income)

        if best_upgrade is None:
            break

        upgrade_idx, cost, income = best_upgrade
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
