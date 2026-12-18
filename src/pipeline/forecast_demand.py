"""Step 5: test four forecasting methods on the last 28 days, then forecast the next 28 days.

Methods: moving average, Holt-Winters, LightGBM, and a blend of moving average + LightGBM.
Run: python src/pipeline/forecast_demand.py
"""
import logging
import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from config import OUTPUTS, PROCESSED

log = logging.getLogger(__name__)
warnings.filterwarnings("ignore")                   # statsmodels prints many fitting warnings

HORIZON = 28                                         # forecast 4 weeks ahead
FEATURES = ["same_day_4w_ago", "same_day_5w_ago", "same_day_6w_ago", "same_day_7w_ago",
            "avg_28_days_before", "weekday", "product_code"]


def load_active_products():
    """Daily flows for the 31 active products only (discontinued products would distort the results)."""
    df = pd.read_parquet(PROCESSED / "daily_flows.parquet")
    active = pd.read_parquet(PROCESSED / "product_status.parquet").query("status == 'Active'")["product"]
    df = df[df["product"].isin(active)].copy()
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values(["product", "date"])


def moving_average(history, future_dates):
    """Average of the last 28 days, shaped by each weekday's share of orders (the Excel approach)."""
    by_weekday = history.groupby(history["date"].dt.day_of_week)["ordered_units"].mean()
    weekday_factor = (by_weekday / by_weekday.mean()).reindex(range(7), fill_value=1)
    return history["ordered_units"].tail(28).mean() * weekday_factor[future_dates.dt.day_of_week].values


def holt_winters(history, days):
    """Exponential smoothing with a trend and a 7-day (weekday) season."""
    model = ExponentialSmoothing(history["ordered_units"].values, trend="add", damped_trend=True,
                                 seasonal="add", seasonal_periods=7).fit()
    return np.clip(model.forecast(days), 0, None)   # no negative forecasts


def add_features(data):
    """Inputs the model learns from. Every one is at least 28 days old, so a whole
    4-week forecast can be made at once without peeking at the future."""
    data = data.copy()
    past = data.groupby("product")["ordered_units"]
    for weeks_back in [4, 5, 6, 7]:                  # same weekday, 4 to 7 weeks earlier
        data[f"same_day_{weeks_back}w_ago"] = past.shift(7 * weeks_back)
    data["avg_28_days_before"] = past.transform(lambda s: s.shift(28).rolling(28).mean())
    data["weekday"] = data["date"].dt.day_of_week
    data["product_code"] = data["product"].astype("category")
    return data


def backtest(df):
    """Hold back the last 28 days, forecast them with each method, and score the methods."""
    test_start = df["date"].max() - pd.Timedelta(days=HORIZON - 1)
    train = df[df["date"] < test_start]
    test = df[df["date"] >= test_start].copy()

    # Methods 1 and 2: one product at a time
    for product, history in train.groupby("product"):
        rows = test["product"] == product
        test.loc[rows, "fc_moving_avg"] = moving_average(history, test.loc[rows, "date"])
        test.loc[rows, "fc_holt_winters"] = holt_winters(history, rows.sum())

    # Method 3: LightGBM, trained on all products together
    data = add_features(df)
    learn = data[(data["date"] < test_start) & data["avg_28_days_before"].notna()]
    model = lgb.LGBMRegressor(n_estimators=400, learning_rate=0.03, min_child_samples=40,
                              objective="tweedie",   # suits demand with many zero days
                              random_state=42, verbose=-1)
    model.fit(learn[FEATURES], learn["ordered_units"])
    test["fc_lightgbm"] = np.clip(model.predict(data.loc[test.index, FEATURES]), 0, None)

    # Method 4: blend = average of the moving average and LightGBM
    test["fc_blend"] = (test["fc_moving_avg"] + test["fc_lightgbm"]) / 2

    # Scores. WAPE = total absolute error / total actual demand (lower is better).
    # Bias = (total forecast - total actual) / total actual (+ = over-forecast).
    test["week"] = test["date"].dt.to_period("W-WED")   # Thursday-Wednesday weeks: 4 full weeks
    weekly = test.groupby(["product", "week"]).sum(numeric_only=True)
    scores = {}
    for m in ["moving_avg", "holt_winters", "lightgbm", "blend"]:
        actual, forecast = test["ordered_units"], test[f"fc_{m}"]
        scores[m] = {
            "WAPE daily %": (actual - forecast).abs().sum() / actual.sum() * 100,
            "WAPE weekly %": (weekly["ordered_units"] - weekly[f"fc_{m}"]).abs().sum() / weekly["ordered_units"].sum() * 100,
            "Bias %": (forecast.sum() - actual.sum()) / actual.sum() * 100,
        }
    scores = pd.DataFrame(scores).T.round(1).rename_axis("model")
    return test.drop(columns="week"), scores, model


def forecast_next_28_days(df, model):
    """Forecast the next 4 weeks with the blend (the best method in the backtest)."""
    future_dates = pd.date_range(df["date"].max() + pd.Timedelta(days=1), periods=HORIZON)
    future = pd.DataFrame([(p, d) for p in df["product"].unique() for d in future_dates], columns=["product", "date"])
    future["ordered_units"] = np.nan

    # LightGBM: retrain on all history, then predict the future rows
    everything = add_features(pd.concat([df, future], ignore_index=True))
    known = everything[everything["ordered_units"].notna() & everything["avg_28_days_before"].notna()]
    model.fit(known[FEATURES], known["ordered_units"])
    future_rows = everything[everything["ordered_units"].isna()]
    future["fc_lightgbm"] = np.clip(model.predict(future_rows[FEATURES]), 0, None)

    # Moving average from the full history, then blend the two
    for product, history in df.groupby("product"):
        rows = future["product"] == product
        future.loc[rows, "fc_moving_avg"] = moving_average(history, future.loc[rows, "date"])
    future["forecast_units"] = ((future["fc_moving_avg"] + future["fc_lightgbm"]) / 2).round()
    future.loc[future["date"].dt.day_of_week == 4, "forecast_units"] = 0   # Fridays: weekly holiday, no orders
    return future[["product", "date", "forecast_units"]]


def main():
    df = load_active_products()
    test, scores, model = backtest(df)
    scores.to_csv(OUTPUTS / "model_scores.csv")
    test.to_csv(OUTPUTS / "forecast_backtest.csv", index=False)
    log.info(f"Model scores:\n{scores.to_string()}")

    future = forecast_next_28_days(df, model)
    future.to_csv(OUTPUTS / "forecast_next_28_days.csv", index=False)
    log.info(f"Forecast saved: {len(future):,} rows, {future['forecast_units'].sum():,.0f} units in the next 28 days")


if __name__ == "__main__":
    main()