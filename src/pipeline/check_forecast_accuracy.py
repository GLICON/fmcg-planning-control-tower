"""Forecast accuracy, bias and tracking signal per product, plus unusual order days."""
import logging

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from config import OUTPUTS, PROCESSED

log = logging.getLogger(__name__)


def accuracy_by_product(test):
    """WAPE, bias and tracking signal per product, with a flag for what a planner should review."""
    test = test.copy()
    test["error"] = test["fc_blend"] - test["ordered_units"]          # + = over-forecast, - = under-forecast
    working_days = test[test["date"].dt.day_of_week != 4]            # leave out Fridays (holiday)

    acc = test.groupby(["product", "product_group"]).agg(actual_units=("ordered_units", "sum"),
                                                         forecast_units=("fc_blend", "sum")).reset_index()

    # WAPE on weekly totals, because production is planned by the week (Thursday-Wednesday weeks)
    weekly = test.groupby(["product", test["date"].dt.to_period("W-WED")])[["ordered_units", "fc_blend"]].sum()
    weekly_error = (weekly["fc_blend"] - weekly["ordered_units"]).abs().groupby("product").sum()
    acc["wape_pct"] = (weekly_error / weekly["ordered_units"].groupby("product").sum() * 100).values
    acc["bias_pct"] = (acc["forecast_units"] - acc["actual_units"]) / acc["actual_units"] * 100

    # Tracking signal = sum of errors / average size of an error.
    # Beyond +/-4 means the forecast is wrong in the same direction day after day.
    acc["tracking_signal"] = working_days.groupby("product")["error"].apply(lambda e: e.sum() / e.abs().mean()).values

    # Flag only what a planner should act on: consistent AND large drift, or a poor forecast
    acc["flag"] = "OK"
    acc.loc[acc["wape_pct"] > 50, "flag"] = "Low accuracy"
    acc.loc[(acc["tracking_signal"].abs() > 4) & (acc["bias_pct"].abs() > 20), "flag"] = "Drifting - review"
    return acc.sort_values("actual_units", ascending=False).round(1)


def find_anomalies(flows):
    """For each product, an Isolation Forest learns what normal daily orders look like
    and flags the oddest 2% of days."""
    anomalies = []
    for product, days in flows.groupby("product"):
        days = days.sort_values("date").copy()
        days["normal_level"] = days["ordered_units"].rolling(28, min_periods=7).mean().shift(1)  # last 4 weeks' average
        days = days.dropna(subset=["normal_level"])
        days["excess_units"] = days["ordered_units"] - days["normal_level"]                      # size of the surprise
        detector = IsolationForest(contamination=0.02, random_state=42)
        days["anomaly"] = detector.fit_predict(days[["ordered_units", "excess_units"]]) == -1
        anomalies.append(days[days["anomaly"]])

    anomalies = pd.concat(anomalies)
    anomalies["type"] = np.where(anomalies["excess_units"] > 0, "Spike", "Drop")
    anomalies = anomalies.sort_values("excess_units", key=abs, ascending=False)   # biggest surprises first
    anomalies = anomalies[["date", "product", "product_group", "ordered_units", "excess_units", "type"]]
    anomalies["excess_units"] = anomalies["excess_units"].round()
    return anomalies


def main():
    test = pd.read_csv(OUTPUTS / "forecast_backtest.csv", parse_dates=["date"])
    acc = accuracy_by_product(test)
    acc.to_csv(OUTPUTS / "forecast_accuracy_by_product.csv", index=False)
    log.info(f"Accuracy flags: {acc['flag'].value_counts().to_dict()}")

    # Anomalies on working days only, for the products in the accuracy table
    flows = pd.read_parquet(PROCESSED / "daily_flows.parquet")
    flows["date"] = pd.to_datetime(flows["date"])
    flows = flows[flows["product"].isin(acc["product"]) & (flows["date"].dt.day_of_week != 4)]
    anomalies = find_anomalies(flows)
    anomalies.to_csv(OUTPUTS / "demand_anomalies.csv", index=False)
    log.info(f"Unusual order days: {len(anomalies)}")


if __name__ == "__main__":
    main()