"""Tests for the cookie clicker game model."""

from pathlib import Path

from cookieclicker.model import (
    GOAL,
    GameData,
    available_upgrades,
    compute_time,
    get_rate,
)


CSV_PATH = Path(__file__).resolve().parent.parent / "upgrades.csv"


def get_data() -> GameData:
    return GameData.from_csv(CSV_PATH)


class TestCSVLoading:
    def test_loads_12_upgrades(self):
        data = get_data()
        assert data.num_upgrades == 12

    def test_click_has_16_levels(self):
        data = get_data()
        assert len(data.upgrades[0].levels) == 16

    def test_click_name(self):
        data = get_data()
        assert data.upgrades[0].name == "Click"

    def test_click_level1_cost_zero(self):
        data = get_data()
        cost, income = data.upgrades[0].levels[0]
        assert cost == 0
        assert income == 5

    def test_auto_oven_constant_income(self):
        data = get_data()
        auto_oven = data.upgrades[1]
        assert auto_oven.name == "Auto-Oven"
        for cost, income in auto_oven.levels:
            assert income == 25

    def test_cookie_cannon_has_3_levels(self):
        data = get_data()
        cannon = data.upgrades[11]
        assert cannon.name == "Cookie Cannon"
        assert len(cannon.levels) == 3


class TestRate:
    def test_initial_rate(self):
        data = get_data()
        levels = data.initial_levels()
        assert get_rate(levels, data) == 5

    def test_rate_after_click_upgrade(self):
        data = get_data()
        # Click at level 2 (bought levels 0 and 1)
        levels = (2,) + (0,) * 11
        rate = get_rate(levels, data)
        assert rate == 10  # 5 + 5

    def test_rate_with_auto_oven(self):
        data = get_data()
        # Click L1 + Auto-Oven L1
        levels = (1, 1) + (0,) * 10
        rate = get_rate(levels, data)
        assert rate == 30  # 5 + 25


class TestComputeTime:
    def test_no_purchases(self):
        data = get_data()
        t = compute_time([], data, goal=100)
        # 100 / 5 = 20
        assert t == 20.0

    def test_single_purchase(self):
        data = get_data()
        # Buy Click L2 (cost=8, income=5): wait 8/5=1.6s, then rate=10
        # Then wait 100/10=10s. Total = 11.6s
        t = compute_time([0], data, goal=100)
        assert abs(t - 11.6) < 1e-9

    def test_two_purchases(self):
        data = get_data()
        # Buy Click L2 (cost=8, income=5): wait 8/5=1.6s, rate=10
        # Buy Click L3 (cost=8, income=10): wait 8/10=0.8s, rate=20
        # Wait 100/20=5.0s. Total = 7.4s
        t = compute_time([0, 0], data, goal=100)
        assert abs(t - 7.4) < 1e-9

    def test_order_matters(self):
        data = get_data()
        # Two different orderings should give different times
        t1 = compute_time([0, 1], data, goal=10000)
        t2 = compute_time([1, 0], data, goal=10000)
        # Both should be valid but likely different
        assert t1 != t2


class TestAvailableUpgrades:
    def test_initial_state(self):
        data = get_data()
        levels = data.initial_levels()
        avail = available_upgrades(levels, data)
        # Should have 12 options (next level for each upgrade)
        # Click: level 1 (index 1), others: level 0 (index 0)
        assert len(avail) == 12

    def test_click_next_is_level2(self):
        data = get_data()
        levels = data.initial_levels()
        avail = available_upgrades(levels, data)
        # Click (idx 0) should offer level 2 (index 1 in levels array)
        click_option = [a for a in avail if a[0] == 0][0]
        assert click_option[1] == 8   # cost of Click L2
        assert click_option[2] == 5   # income of Click L2

    def test_maxed_upgrade_not_available(self):
        data = get_data()
        # Max out Cookie Cannon (3 levels)
        levels = list(data.initial_levels())
        levels[11] = 3  # Cookie Cannon maxed
        avail = available_upgrades(tuple(levels), data)
        cannon_options = [a for a in avail if a[0] == 11]
        assert len(cannon_options) == 0
