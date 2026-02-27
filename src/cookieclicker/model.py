"""Game model for the cookie clicker optimization problem.

Loads upgrade data from CSV, provides state representation, and computes
total time for a given purchase strategy using the continuous model.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

GOAL = 100_000_000_000  # 100 billion cookies


@dataclass
class UpgradeLine:
    """One of the 12 upgrade types (Click, Auto-Oven, etc.).

    Attributes:
        name: Display name of the upgrade.
        index: 0-based index (order in the CSV).
        levels: List of (cost, marginal_income) for each level, 0-indexed.
            levels[0] is level 1 in the game's numbering.
    """
    name: str
    index: int
    levels: list[tuple[int, float]]
    max_efficiency: float = 0.0
    max_remaining_efficiency: list[float] = field(default_factory=list)
    remaining_income: list[float] = field(default_factory=list)


@dataclass
class GameData:
    """All upgrade data for the game, loaded from the CSV."""
    upgrades: list[UpgradeLine]

    @classmethod
    def from_csv(cls, path: str | Path) -> GameData:
        """Load upgrade data from a CSV file.

        Expected columns: Upgrade, Level, Cost, Income.
        """
        path = Path(path)
        upgrades_dict: dict[str, list[tuple[int, int, int]]] = {}

        with open(path, "r") as f:
            reader = csv.DictReader(f)
            for row in reader:
                name = row.get("Upgrade", "").strip()
                if not name:
                    continue
                level = int(row["Level"])
                cost = int(row["Cost"])
                income = int(row["Income"])

                if name == "Click":
                    # based on real testing of click efficiency
                    income = int(income * 0.75)

                if name not in upgrades_dict:
                    upgrades_dict[name] = []
                upgrades_dict[name].append((level, cost, income))

        upgrade_lines = []
        for idx, (name, levels_data) in enumerate(upgrades_dict.items()):
            levels_data.sort(key=lambda x: x[0])
            levels = [(cost, income) for _, cost, income in levels_data]

            # Compute max efficiency (income/cost) for remaining levels starting from each index
            # max_remaining_efficiency[i] = max(efficiency of level i, i+1, ...)
            # We need an entry for when all levels are bought (index = len(levels)) which is 0.0
            max_remaining = [0.0] * (len(levels) + 1)
            # remaining_income[i] = sum(income of level i, i+1, ...)
            remaining_inc = [0.0] * (len(levels) + 1)

            # Start from the end
            current_max = 0.0
            current_inc_sum = 0.0
            for i in range(len(levels) - 1, -1, -1):
                cost, income = levels[i]
                eff = 0.0
                if cost > 0:
                    eff = income / cost
                # For cost 0, eff is infinite? We can cap or ignore.

                current_max = max(current_max, eff)
                max_remaining[i] = current_max

                current_inc_sum += income
                remaining_inc[i] = current_inc_sum

            # max_efficiency (global) is just max_remaining[0]
            global_max_eff = max_remaining[0]

            upgrade_lines.append(UpgradeLine(
                name=name,
                index=idx,
                levels=levels,
                max_efficiency=global_max_eff,
                max_remaining_efficiency=max_remaining,
                remaining_income=remaining_inc
            ))

        return cls(upgrades=upgrade_lines)

    @property
    def num_upgrades(self) -> int:
        return len(self.upgrades)

    @property
    def max_levels(self) -> tuple[int, ...]:
        """Maximum number of levels for each upgrade line."""
        return tuple(len(u.levels) for u in self.upgrades)

    def initial_levels(self) -> tuple[int, ...]:
        """Starting levels: Click at 1, everything else at 0."""
        return (1,) + (0,) * (self.num_upgrades - 1)

    def initial_rate(self) -> float:
        """Starting CPS (Click level 1 income)."""
        return self.upgrades[0].levels[0][1]


def get_rate(levels: tuple[int, ...], data: GameData) -> float:
    """Compute total CPS for a given levels tuple."""
    total = 0.0
    for i, upgrade in enumerate(data.upgrades):
        for j in range(levels[i]):
            total += upgrade.levels[j][1]
    return total


def available_upgrades(
    levels: tuple[int, ...], data: GameData
) -> list[tuple[int, int, float]]:
    """Return available upgrades as (upgrade_idx, cost, marginal_income).

    An upgrade is available if the current level is below the max level
    for that upgrade line.
    """
    result = []
    for i, upgrade in enumerate(data.upgrades):
        lvl = levels[i]
        if lvl < len(upgrade.levels):
            cost, income = upgrade.levels[lvl]
            result.append((i, cost, income))
    return result


def compute_time(sequence: list[int], data: GameData, goal: float = GOAL) -> float:
    """Compute total time for a strategy (continuous model).

    Args:
        sequence: List of upgrade indices. Each entry i means
            "buy the next level of upgrade i."
        data: Game data with all upgrade info.
        goal: Cookie target (default 100 billion).

    Returns:
        Total time in seconds.

    In the continuous model, after each purchase the player has exactly
    0 cookies. The time to buy upgrade with cost c at rate r is c/r.
    After all purchases, remaining time is goal / final_rate.
    """
    levels = list(data.initial_levels())
    rate = data.initial_rate()
    total_time = 0.0

    for upgrade_idx in sequence:
        lvl = levels[upgrade_idx]
        if lvl >= len(data.upgrades[upgrade_idx].levels):
            raise ValueError(
                f"Upgrade {upgrade_idx} ({data.upgrades[upgrade_idx].name}) "
                f"has no more levels (at level {lvl})"
            )

        cost, income = data.upgrades[upgrade_idx].levels[lvl]
        total_time += cost / rate
        levels[upgrade_idx] = lvl + 1
        rate += income

    # Final wait to reach goal
    if goal > 0 and rate > 0:
        total_time += goal / rate

    return total_time


def compute_time_from_state(
    sequence: list[int],
    levels: tuple[int, ...],
    rate: float,
    data: GameData,
    goal: float = GOAL,
) -> float:
    """Compute time for a strategy starting from a given state.

    Like compute_time but starts from an arbitrary state instead of
    the initial state.
    """
    levels_list = list(levels)
    current_rate = rate
    total_time = 0.0

    for upgrade_idx in sequence:
        lvl = levels_list[upgrade_idx]
        cost, income = data.upgrades[upgrade_idx].levels[lvl]
        total_time += cost / current_rate
        levels_list[upgrade_idx] = lvl + 1
        current_rate += income

    if goal > 0 and current_rate > 0:
        total_time += goal / current_rate

    return total_time
