"""Solvers for the cookie clicker optimization problem.

Primary solver: exact DP with memoization and pruning.
Fallback: greedy heuristic.
"""

from __future__ import annotations

import sys
import time
import math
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
    candidates: list[tuple[int, int, float]],
) -> list[tuple[int, int, float]]:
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
    max_states: int = 1_000_000,
) -> SolveResult:
    """Exact solver using A* search.

    Replaces the DFS-DP approach with A* to prioritize promising paths.
    State: tuple of upgrade levels.
    g(s): Time elapsed to reach state s.
    h(s): Estimated remaining time to goal (using safe continuous relaxation).
    f(s) = g(s) + h(s).
    """
    import heapq

    start_wall = time.time()
    initial_levels = data.initial_levels()

    # Priority queue stores (f_score, g_score, state_levels)
    # Use g_score as tie breaker, or just let tuple comparison handle it.
    # Note: simple tuple comparison works nicely.
    pq = []

    # Initial upper bound via Greedy
    # This drastic pruning helps A* focus on competitive solutions
    greedy_res = greedy_solve(data, goal, verbose=False)
    best_total_time = greedy_res.total_time
    best_sequence_list = greedy_res.sequence
    if verbose:
        print(f"  Greedy upper bound: {best_total_time:.2f}s")

    start_rate = get_rate(initial_levels, data)
    best_sequence_map = {} # Map state -> (prev_state, upgrade_idx) for reconstruction
    final_best_state = None

    # Visited states: map levels -> min_g_score seen
    visited_g = {}

    # Initial push
    # H-score for start
    # We can reuse the heuristics logic.
    # Logic extracted to helper or inline. Inline for perf.

    def heuristic(rate: float, levels: tuple[int, ...]) -> float:
        # Safe Lower Bound Pruning (Multi-tier)
        max_normal_eff = 0.0

        # Simulate acquiring "Bonus" items (High Efficiency)
        # Assuming we buy them immediately in order (optimal for high eff items)
        sim_time = 0.0
        sim_rate = rate

        for i in range(len(data.upgrades)):
            if levels[i] < data.max_levels[i]:
                # Check eff of best remaining level
                best_rem_eff = data.upgrades[i].max_remaining_efficiency[levels[i]]

                if best_rem_eff > 0.2:
                    current_lvl = levels[i]
                    line_levels = data.upgrades[i].levels

                    while current_lvl < len(line_levels):
                         cost, inc = line_levels[current_lvl]
                         eff = inc / cost

                         if eff <= 0.2:
                             # No longer a bonus. The rest contributes to max_normal_eff.
                             rem_eff = data.upgrades[i].max_remaining_efficiency[current_lvl]
                             max_normal_eff = max(max_normal_eff, rem_eff)
                             break

                         # Admissibility Check:
                         if cost >= goal:
                             break

                         sim_time += cost / sim_rate
                         sim_rate += inc
                         current_lvl += 1
                else:
                    max_normal_eff = max(max_normal_eff, best_rem_eff)

        # After simulating "Bonus" acquisition, calculate time to goal with Normal efficiency
        if max_normal_eff > 1e-9:
             return sim_time + math.log(1 + goal * max_normal_eff / sim_rate) / max_normal_eff
        else:
             return sim_time + goal / sim_rate

    start_h = heuristic(start_rate, initial_levels)
    heapq.heappush(pq, (start_h, 0.0, initial_levels))
    visited_g[initial_levels] = 0.0

    states_explored = 0
    final_best_state = None

    while pq:
        f, g, levels = heapq.heappop(pq)

        if f >= best_total_time:
            # Prune: Even with optimistic heuristic, this path is worse than best known
            continue

        states_explored += 1
        if verbose and states_explored % 100_000 == 0:
             print(f"  States: {states_explored:,}, PQ: {len(pq):,}, "
                   f"Best: {best_total_time:.2f}, Current f: {f:.2f}")

        if states_explored >= max_states:
            if verbose:
                print(f"  Reached max states ({max_states}). Returning best found so far.")
            curr = final_best_state
            break

        # If this path is worse than already visited state
        if levels in visited_g and visited_g[levels] < g - 1e-9:
            continue

        rate = get_rate(levels, data)

        # Check "Wait to Goal" strategy
        wait_time = goal / rate if rate > 0 else float('inf')
        total_wait = g + wait_time

        if total_wait < best_total_time:
            best_total_time = total_wait
            final_best_state = levels
            # We don't stop here, but we tightened the bound.

        # Explore neighbors
        candidates = available_upgrades(levels, data)
        candidates = dominance_prune(candidates)

        for upgrade_idx, cost, income in candidates:
            # Safe break-even check?
            # Theoretically unsafe if efficiency increases, but with safe bounds?
            # Safest is NO pruning here beyond strict dominance.
            # But let's keep it minimal.

            # Simple check: If cost > goal, obviously don't buy? (Assuming no resell)
            # Actually cost is paid from cookies.
            # If cost > remaining needed?
            # Just rely on A* f-score.

            new_g = g + cost / rate

            # Optimization: If new_g already worse than best, skip
            if new_g >= best_total_time:
                continue

            new_levels_list = list(levels)
            new_levels_list[upgrade_idx] += 1
            new_levels = tuple(new_levels_list)

            if new_levels in visited_g and visited_g[new_levels] <= new_g:
                continue

            visited_g[new_levels] = new_g

            # New rate for heuristic
            # current rate for heuristic is 'rate + income'
            new_h = heuristic(rate + income, new_levels)
            new_f = new_g + new_h

            if new_f < best_total_time:
                heapq.heappush(pq, (new_f, new_g, new_levels))
                best_sequence_map[new_levels] = (levels, upgrade_idx)

    # Reconstruct sequence
    if final_best_state is None:
        # A* didn't find a solution better than greedy (or at all), return greedy
        sequence = best_sequence_list
    else:
        # Reconstruct from best state found
        sequence = []
        curr = final_best_state
        while curr != initial_levels:
            prev, idx = best_sequence_map[curr]
            sequence.append(idx)
            curr = prev
        sequence.reverse()

    wall_time = time.time() - start_wall
    if verbose:
        print(f"A* complete: {states_explored:,} states in {wall_time:.2f}s")

    return SolveResult(
        sequence=sequence,
        total_time=best_total_time,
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
