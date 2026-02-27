"""CLI entry point for the cookie clicker optimizer."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from cookieclicker.model import GOAL, GameData, compute_time, get_rate
from cookieclicker.solver import dp_solve, greedy_solve, sa_solve


def find_csv() -> Path:
    """Locate upgrades.csv relative to this file or cwd."""
    # Try relative to package
    pkg_dir = Path(__file__).resolve().parent.parent.parent
    candidate = pkg_dir / "upgrades.csv"
    if candidate.exists():
        return candidate
    # Try cwd
    candidate = Path.cwd() / "upgrades.csv"
    if candidate.exists():
        return candidate
    raise FileNotFoundError(
        "Could not find upgrades.csv. "
        "Run from the project root or pass --csv path."
    )


def format_time(seconds: float) -> str:
    """Format seconds into a human-readable string."""
    if seconds < 60:
        return f"{seconds:.2f}s"
    minutes, secs = divmod(seconds, 60)
    if minutes < 60:
        return f"{int(minutes)}m {secs:.1f}s"
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return f"{int(hours)}h {int(minutes)}m {secs:.0f}s"
    days, hours = divmod(hours, 24)
    return f"{int(days)}d {int(hours)}h {int(minutes)}m"


def format_cookies(n: float) -> str:
    """Format cookie count with suffix."""
    if n >= 1e9:
        return f"{n / 1e9:.2f}B"
    if n >= 1e6:
        return f"{n / 1e6:.2f}M"
    if n >= 1e3:
        return f"{n / 1e3:.1f}K"
    return f"{n:.0f}"


ID_MAPPING = {
    1: "a1", 2: "a2",
    3: "b1", 4: "b2", 5: "b3", 6: "b4", 7: "b5",
    8: "c1", 9: "c2", 10: "c3", 11: "c4", 12: "c5"
}


def format_compressed_cost(n: float) -> str:
    """Format cost for the compressed instruction list (e.g., 17K)."""
    if n >= 1e9:
        return f"{int(n / 1e9)}B"
    if n >= 1e6:
        return f"{int(n / 1e6)}M"
    if n >= 1e3:
        return f"{int(n / 1e3)}K"
    return str(int(n))


def print_strategy(sequence: list[int], data: GameData, goal: float) -> None:
    """Print a detailed breakdown of the strategy."""
    levels = list(data.initial_levels())
    rate = data.initial_rate()
    total_time = 0.0
    total_spent = 0

    print(f"\n{'#':>3}  {'Upgrade':<20} {'ID':>3} {'Lvl':>3}  {'Cost':>10}  "
          f"{'CPS After':>12}  {'Wait':>10}  {'Cumul Time':>12}")
    print("-" * 88)

    for i, upgrade_idx in enumerate(sequence):
        upgrade = data.upgrades[upgrade_idx]
        lvl = levels[upgrade_idx]
        cost, income = upgrade.levels[lvl]

        wait = cost / rate
        total_time += wait
        total_spent += cost
        levels[upgrade_idx] = lvl + 1
        rate += income

        display_id = ID_MAPPING.get(upgrade.index + 1, str(upgrade.index + 1))
        print(
            f"{i + 1:>3}  {upgrade.name:<20} {display_id:>3} {lvl + 1:>3}  "
            f"{format_cookies(cost):>10}  "
            f"{format_cookies(rate):>12}  "
            f"{format_time(wait):>10}  "
            f"{format_time(total_time):>12}"
        )

    # Final wait
    final_wait = goal / rate
    total_time += final_wait
    print("-" * 88)
    print(
        f"{'':>3}  {'[wait for goal]':<20} {'':>3} {'':>3}  "
        f"{'':>10}  "
        f"{format_cookies(rate):>12}  "
        f"{format_time(final_wait):>10}  "
        f"{format_time(total_time):>12}"
    )
    print(f"\nTotal purchases: {len(sequence)}")
    print(f"Total spent: {format_cookies(total_spent)}")
    print(f"Final CPS: {format_cookies(rate)}")
    print(f"Total time: {format_time(total_time)}")

    # Add compressed instruction list
    token_map = {
        1: "click", 2: "oven",
        3: "b1", 4: "b2", 5: "b3", 6: "b4", 7: "b5",
        8: "c1", 9: "c2", 10: "c3", 11: "c4", 12: "c5"
    }

    # Data for compressed list was already simulated above in purchases list
    # Let's recreate the purchases list because the above loop didn't save it
    # Actually, we can just do it again or modify the loop above.
    # To keep it clean and localized, let's just use the info from the loop above if we save it.

    # Grouping based on the simulated results
    # (Since we need wait times and costs which were computed in the main loop)
    # Re-running the simulation logic once more specifically for this is fine.

    levels = list(data.initial_levels())
    rate = data.initial_rate()
    purchases_stats = []
    for upgrade_idx in sequence:
        upgrade = data.upgrades[upgrade_idx]
        lvl = levels[upgrade_idx]
        cost, income = upgrade.levels[lvl]
        wait = cost / rate
        purchases_stats.append({"id": upgrade_idx + 1, "wait": wait, "cost": cost})
        levels[upgrade_idx] += 1
        rate += income

    groups = []
    i = 0
    while i < len(purchases_stats):
        p = purchases_stats[i]
        if p["id"] == 1:
            start_idx = i
            while i < len(purchases_stats) and purchases_stats[i]["id"] == 1:
                i += 1
            seq = purchases_stats[start_idx:i]
            token = f"click past {format_compressed_cost(seq[-1]['cost'])}" if len(seq) > 1 else "click"
            groups.append({"token": token, "wait_times": [x["wait"] for x in seq]})
        else:
            token = token_map.get(p["id"], str(p["id"]))
            groups.append({"token": token, "wait_times": [p["wait"]]})
            i += 1

    max_wait_seen = 0.0
    lines = []
    current_line = []
    for idx, group in enumerate(groups):
        first_wait = group["wait_times"][0]
        should_break = idx > 0 and max_wait_seen > 0 and first_wait > 0.8 * max_wait_seen
        should_comma = idx > 0 and not should_break and first_wait > 6

        if should_break and current_line:
            lines.append(" ".join(current_line))
            current_line = []

        item = group["token"]
        if should_comma and current_line:
            current_line[-1] += ","
        current_line.append(item)

        for w in group["wait_times"]:
            max_wait_seen = max(max_wait_seen, w)

    if current_line:
        lines.append(" ".join(current_line))

    print("\nCompressed instructions:")
    print("\n".join(lines))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Find the optimal cookie clicker strategy.",
    )
    parser.add_argument(
        "--method",
        choices=["dp", "greedy", "sa"],
        default="dp",
        help="Solver method (default: dp; sa = simulated annealing)",
    )
    parser.add_argument(
        "--iterations",
        type=int,
        default=100_000,
        help="Number of iterations for SA (default: 100,000)",
    )
    parser.add_argument(
        "--goal",
        type=float,
        default=GOAL,
        help=f"Cookie target (default: {GOAL:.0f})",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=None,
        help="Path to upgrades.csv",
    )
    parser.add_argument(
        "--brief",
        action="store_true",
        help="Print only the total time (no strategy breakdown)",
    )
    args = parser.parse_args(argv)

    csv_path = args.csv if args.csv else find_csv()
    data = GameData.from_csv(csv_path)

    print(f"Loaded {data.num_upgrades} upgrade lines from {csv_path}")
    print(f"Goal: {format_cookies(args.goal)} cookies")
    print(f"Method: {args.method}")
    print()

    if args.method == "dp":
        result = dp_solve(data, goal=args.goal)
    elif args.method == "greedy":
        result = greedy_solve(data, goal=args.goal)
    elif args.method == "sa":
        result = sa_solve(data, goal=args.goal, iterations=args.iterations)
    else:
        print(f"Unknown method: {args.method}", file=sys.stderr)
        sys.exit(1)

    print(f"\nOptimal time: {format_time(result.total_time)}")
    if result.states_explored > 0:
        print(f"States explored: {result.states_explored:,}")
    print(f"Solver wall time: {result.wall_time:.2f}s")

    if not args.brief:
        print_strategy(result.sequence, data, args.goal)

    # Print compact sequence
    print(f"\nCompact sequence ({len(result.sequence)} purchases):")
    names = [data.upgrades[i].name for i in result.sequence]
    # Show as upgrade indices (1-based for user readability)
    indices = [str(i + 1) for i in result.sequence]
    print(" ".join(indices))


if __name__ == "__main__":
    main()
