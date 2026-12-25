"""Unit tests for the planning maths in check_inventory_health.py."""

import pandas as pd
import pytest

from check_inventory_health import Z, abc_class, reorder_point, safety_stock


def test_95_percent_service_level_is_z_1_645():
    assert Z == pytest.approx(1.645, abs=0.001)


def test_safety_stock():
    # z x daily standard deviation x square root of lead time = 1.645 x 10 x 2
    assert safety_stock(1.645, daily_sd=10, lead_time=4) == pytest.approx(32.9)


def test_no_safety_stock_when_demand_never_changes():
    assert safety_stock(1.645, daily_sd=0, lead_time=9) == 0


def test_reorder_point():
    # demand during the lead time (100 x 4) plus the safety stock
    assert reorder_point(daily_avg=100, lead_time=4, safety=32.9) == pytest.approx(432.9)


def test_abc_class():
    # cumulative shares: 50%, 80%, 95%, 100%
    tonnes = pd.Series([50, 30, 15, 5])
    assert list(abc_class(tonnes)) == ["A", "A", "B", "C"]