"""Step 7: inventory health for every active product.

Safety stock, reorder point, fill rate, stock ageing (FIFO), ABC/XYZ segments, risk flags,
and an SAP-ready proposal for MARC-EISBE (safety stock) and MARC-MINBE (reorder point).
Run: python src/pipeline/check_inventory_health.py
"""
import logging
from statistics import NormalDist

import numpy as np
import pandas as pd

from config import OUTPUTS, PROCESSED

log = logging.getLogger(__name__)

# Service level = how often we want to avoid running out during a replenishment cycle.
# The z-score turns it into "how many standard deviations of demand to cover": 95% -> 1.645.
SERVICE_LEVEL = 0.95
Z = NormalDist().inv_cdf(SERVICE_LEVEL)


def safety_stock(z, daily_sd, lead_time):
    """Buffer that covers demand being higher than average while waiting for the next batch."""
    return z * daily_sd * np.sqrt(lead_time)


def reorder_point(daily_avg, lead_time, safety):
    """When stock falls to this level, trigger the next production run."""
    return daily_avg * lead_time + safety


def abc_class(tonnes):
    """A = products making up the first 80% of tonnes, B = the next 15%, C = the last 5%.
    `tonnes` must be sorted from largest to smallest."""
    cumulative_share = tonnes.cumsum() / tonnes.sum()
    return np.select([cumulative_share <= 0.80, cumulative_share <= 0.95], ["A", "B"], "C")


def plan_product(product, p, last_day):
    """Planning numbers for one product. `p` = all the days for that product, indexed by date.
    Returns one row of results and the production batches that make up today's stock."""
    # 1. Rebuild the stock level: up by production, down by deliveries. The opening stock is
    #    unknown, so use the smallest amount that never lets stock go below zero.
    running_balance = (p["produced_units"] - p["delivered_units"]).cumsum()
    stock = running_balance - min(0, running_balance.min())
    avg_stock = stock.tail(28).mean()

    # 2. Daily demand over the last 48 working days (Fridays are the weekly holiday, so left out)
    recent = p[p.index.day_of_week != 4]["ordered_units"].tail(48)
    daily_avg = recent.mean()                       # average units ordered per working day
    daily_sd = recent.std()                         # how much daily demand jumps around

    # 3. Lead time = average days between production runs, kept between 1 and 30.
    #    With fewer than 2 runs there is no gap to measure, so assume 30 days.
    run_dates = p.index[p["produced_units"] > 0]
    if len(run_dates) > 1:
        lead_time = float(np.clip(pd.Series(run_dates).diff().dt.days.mean(), 1, 30))
    else:
        lead_time = 30.0

    # 4. Safety stock and reorder point
    safety = safety_stock(Z, daily_sd, lead_time)
    reorder = reorder_point(daily_avg, lead_time, safety)

    # 5. Stock ageing (first in, first out): today's stock comes from the newest production runs
    #    Walk back from the newest run until today's stock is covered, and record each batch's age.
    batches = []
    to_cover = stock.iloc[-1]                       # stock on the last day
    newest_first = p.loc[p["produced_units"] > 0, "produced_units"][::-1]   # [::-1] = newest first
    for run_date, qty in newest_first.items():
        if to_cover <= 0:
            break                                   # all of today's stock is accounted for
        units = min(qty, to_cover)                  # the whole batch, or just what is left
        batches.append({"product": product, "units": units, "age_days": (last_day - run_date).days})
        to_cover -= units

    row = {
        "product": product,
        "product_group": p["product_group"].iloc[0],
        "avg_stock_28d": round(avg_stock),
        "avg_daily_demand": round(daily_avg, 2),
        "sd_daily_demand": round(daily_sd, 2),
        "lead_time_days": round(lead_time, 2),
        "safety_stock": round(safety),
        "reorder_point": round(reorder),
        "days_of_cover": round(avg_stock / daily_avg, 1) if daily_avg else None,
        "fill_rate_pct": round(p["delivered_units"].sum() / p["ordered_units"].sum() * 100, 1),
        "production_vs_orders_pct": round(p["produced_units"].sum() / p["ordered_units"].sum() * 100, 1),
        "ordered_tonnes": p["ordered_tonnes"].sum(),   # used for ABC (weight, as there are no prices)
    }
    return row, batches


def add_flags_and_segments(inv, df):
    """Risk flag (first match wins), ABC by tonnes and XYZ by how steady weekly demand is."""
    inv["risk"] = np.select(
        [inv["fill_rate_pct"] < 95,
         inv["avg_stock_28d"] < inv["safety_stock"],
         (inv["days_of_cover"] > 14) & (inv["days_of_cover"] > 3 * inv["lead_time_days"])],
        ["Service risk (fill rate < 95%)", "Low cover (below safety stock)", "Excess risk"],
        default="Healthy")

    inv = inv.sort_values("ordered_tonnes", ascending=False)
    inv["abc"] = abc_class(inv["ordered_tonnes"])

    weekly = df.groupby(["product", df["date"].dt.to_period("W-WED")])["ordered_units"].sum()
    cv = weekly.groupby("product").std() / weekly.groupby("product").mean()   # coefficient of variation
    inv["xyz"] = np.select([inv["product"].map(cv) <= 0.5, inv["product"].map(cv) <= 1.0], ["X", "Y"], "Z")
    inv["segment"] = inv["abc"] + inv["xyz"]
    return inv


def main():
    df = pd.read_parquet(PROCESSED / "daily_flows.parquet")
    active = pd.read_parquet(PROCESSED / "product_status.parquet").query("status == 'Active'")["product"]
    df = df[df["product"].isin(active)].copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["product", "date"])
    last_day = df["date"].max()

    results, stock_batches = [], []
    for product, p in df.groupby("product"):
        row, batches = plan_product(product, p.set_index("date"), last_day)
        results.append(row)
        stock_batches.extend(batches)

    inv = add_flags_and_segments(pd.DataFrame(results), df)
    batches = pd.DataFrame(stock_batches)
    batches["age_band"] = pd.cut(batches["age_days"], [-1, 30, 90, 180, 10_000],
                                 labels=["0-30", "31-90", "91-180", "180+"])
    inv.to_csv(OUTPUTS / "inventory_health.csv", index=False)
    batches.to_csv(OUTPUTS / "stock_ageing_batches.csv", index=False)

    # SAP-ready proposal: EISBE = safety stock, MINBE = reorder point (table MARC, by plant)
    marc = pd.read_parquet(PROCESSED / "marc.parquet")
    sap = marc.merge(inv, left_on="MATNR", right_on="product")
    sap = sap.rename(columns={"safety_stock": "EISBE", "reorder_point": "MINBE"})
    sap = sap[["MATNR", "WERKS", "EISBE", "MINBE", "segment", "risk"]].sort_values("MATNR")
    sap.to_csv(OUTPUTS / "sap_marc_safety_stock_proposal.csv", index=False)

    log.info(f"{len(inv)} products. Risk: {inv['risk'].value_counts().to_dict()}")


if __name__ == "__main__":
    main()