"""Unit tests for forecast_demand.py and check_forecast_accuracy.py."""
import pandas as pd
import pytest

from check_forecast_accuracy import accuracy_by_product
from forecast_demand import add_features


def one_product(days=90):
    """One product with orders of 1, 2, 3, ... units, so every value shows which day it came from."""
    dates = pd.date_range("2023-01-01", periods=days, freq="D")
    return pd.DataFrame({"product": "P1", "date": dates, "ordered_units": range(1, days + 1)})


def test_features_only_use_data_at_least_28_days_old():
    data = add_features(one_product())
    day = 70                # any day with enough history
    orders = data["ordered_units"]
    assert data.loc[day, "same_day_4w_ago"] == orders[day - 28]
    assert data.loc[day, "same_day_7w_ago"] == orders[day - 49]
    assert data.loc[day, "avg_28_days_before"] == orders[day - 55:day - 27].mean()   # days 15 to 42


def test_changing_the_last_27_days_does_not_change_todays_features():
    # If a feature used recent data, editing those days would change it: that would be leakage
    original = add_features(one_product())
    edited = one_product()
    edited.loc[43:69, "ordered_units"] = 9999                  # the 27 days before day 70
    edited = add_features(edited)
    features = ["same_day_4w_ago", "same_day_5w_ago", "same_day_6w_ago", "same_day_7w_ago", "avg_28_days_before"]
    pd.testing.assert_series_equal(original.loc[70, features], edited.loc[70, features])


def test_wape_and_bias_for_a_forecast_10_percent_too_high():
    dates = pd.date_range("2023-03-02", periods=14, freq="D")          # two Thursday-Wednesday weeks
    test = pd.DataFrame({"product": "P1", "product_group": "G1", "date": dates, "ordered_units": 100.0})
    test["fc_blend"] = 110.0
    acc = accuracy_by_product(test)
    assert acc.loc[0, "wape_pct"] == pytest.approx(10.0)
    assert acc.loc[0, "bias_pct"] == pytest.approx(10.0)               # + = over-forecast