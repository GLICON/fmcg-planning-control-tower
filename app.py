"""FMCG Planning Control Tower: a web app with one tab per planning view.
Run: streamlit run app.py   (it only reads the CSV files in outputs/)"""

from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

OUT = Path(__file__).parent / "outputs"
BLUE, ORANGE = "#2a78d6", "#eb6834"

st.set_page_config(page_title="FMCG Planning Control Tower", page_icon="📦", layout="wide")


@st.cache_data                                    # read each file once, then keep it in memory
def load(name, **options):
    return pd.read_csv(OUT / name, **options)


def chart(fig, height=340):
    """Show a chart with the same clean style everywhere."""
    fig.update_layout(template="plotly_white", height=height, margin=dict(l=10, r=10, t=40, b=10),
                      legend=dict(orientation="h", y=1.1))
    st.plotly_chart(fig, width="stretch")

# Stop with a clear message if any results are missing (instead of a long error)
FILES = ["daily_flows.csv", "inventory_health.csv", "model_scores.csv", "forecast_accuracy_by_product.csv",
         "demand_anomalies.csv", "forecast_next_28_days.csv", "stock_ageing_batches.csv",
         "sap_marc_safety_stock_proposal.csv"]
missing = [f for f in FILES if not (OUT / f).exists()]
if missing:
    st.error(f"Missing results: {', '.join(missing)}. Run `python src/run_pipeline.py` first.")
    st.stop()

# Load the results from the notebooks
flows = load("daily_flows.csv", parse_dates=["date"])
inv = load("inventory_health.csv")
scores = load("model_scores.csv").set_index("model")
accuracy = load("forecast_accuracy_by_product.csv")
anomalies = load("demand_anomalies.csv", parse_dates=["date"])
future = load("forecast_next_28_days.csv", parse_dates=["date"])
ageing = load("stock_ageing_batches.csv")

st.title("📦 FMCG Planning Control Tower")
st.caption("31 active products · real FMCG manufacturer data (SupplyGraph), 1 Jan – 9 Aug 2023")
tabs = st.tabs(["Overview", "Demand & Forecast", "Forecast Accuracy", "Inventory Health", "SAP & Excel", "AI Memo"])

# ---- Tab 1: headline numbers and network demand
with tabs[0]:
    fill_rate = flows["delivered_units"].sum() / flows["ordered_units"].sum() * 100
    fresh = ageing.loc[ageing["age_days"] <= 30, "units"].sum() / ageing["units"].sum() * 100
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Network fill rate", f"{fill_rate:.1f}%")
    c2.metric("Weekly forecast error (blend)", f"{scores.loc['blend', 'WAPE weekly %']:.1f}%")
    c3.metric("Products needing attention", f"{(inv['risk'] != 'Healthy').sum()} of {len(inv)}")
    c4.metric("Stock under 30 days old", f"{fresh:.1f}%")

    # Weekly totals (Thursday-Wednesday weeks); iloc[1:] drops the first part-week
    weekly = flows.set_index("date")[["ordered_units", "delivered_units"]].resample("W-WED").sum().iloc[1:]
    fig = go.Figure()
    fig.add_scatter(x=weekly.index, y=weekly["ordered_units"], name="Ordered", line_color=BLUE)
    fig.add_scatter(x=weekly.index, y=weekly["delivered_units"], name="Delivered", line_color=ORANGE)
    chart(fig.update_layout(title="Network demand vs deliveries (units per week)"))

# ---- Tab 2: one product's history and forecast
with tabs[1]:
    products = sorted(inv["product"])
    product = st.selectbox("Product", products, index=products.index("ATN01K24P"))
    history = flows[flows["product"] == product].set_index("date")["ordered_units"].resample("W-WED").sum().iloc[1:]
    forecast = future[future["product"] == product].set_index("date")["forecast_units"].resample("W-WED").sum()
    fig = go.Figure()
    fig.add_scatter(x=history.index, y=history, name="Ordered", line_color=BLUE)
    fig.add_scatter(x=forecast.index, y=forecast, name="Forecast (blend)", line=dict(color=BLUE, dash="dash"))
    chart(fig.update_layout(title=f"{product}: weekly orders and the next 4 weeks"))

# ---- Tab 3: which forecast is best, accuracy by product, unusual days
with tabs[2]:
    names = ["Moving average", "Holt-Winters", "LightGBM (ML)", "Blend"]
    c1, c2 = st.columns(2)    
    with c1:
        chart(go.Figure(go.Bar(x=names, y=scores["WAPE weekly %"], marker_color=BLUE, text=scores["WAPE weekly %"],
                               texttemplate="%{text:.1f}%"))
              .update_layout(title="Weekly error %: lower is better"), 300)
    with c2:
        chart(go.Figure(go.Bar(x=names, y=scores["Bias %"], marker_color=ORANGE, text=scores["Bias %"],
                               texttemplate="%{text:+.1f}%"))
              .update_layout(title="Bias %: closer to 0 is better"), 300)
    st.info("No single model wins: blending the moving average with LightGBM gives the lowest weekly error.")
    st.dataframe(accuracy, hide_index=True, width="stretch")

    st.subheader("Unusual order days found by AI (Isolation Forest)")
    fig = go.Figure()
    for kind, colour in [("Spike", BLUE), ("Drop", ORANGE)]:
        part = anomalies[anomalies["type"] == kind]
        fig.add_scatter(x=part["date"], y=part["excess_units"], mode="markers", name=kind,
                        marker_color=colour, text=part["product"])
    fig.add_vrect(x0="2023-02-01", x1="2023-03-22", fillcolor="#cde2fb", opacity=0.4, line_width=0,
                  annotation_text="Pre-Ramadan buying")                 # shade the pre-Ramadan weeks
    chart(fig.update_layout(title="Units above or below the product's 4-week average"), 360)

# ---- Tab 4: stock risks, ABC/XYZ and stock age
with tabs[3]:
    counts = inv["risk"].value_counts()
    for col, risk in zip(st.columns(4), ["Healthy", "Low cover (below safety stock)",
                                          "Excess risk", "Service risk (fill rate < 95%)"]):
        col.metric(risk, int(counts.get(risk, 0)))
    st.dataframe(inv[inv["risk"] != "Healthy"][["product", "segment", "risk", "fill_rate_pct",
                 "production_vs_orders_pct", "avg_stock_28d", "safety_stock", "days_of_cover"]],
                 hide_index=True, width="stretch")

    c1, c2 = st.columns(2)
    with c1:   # number of products in each ABC x XYZ box
        grid = pd.crosstab(inv["abc"], inv["xyz"]).reindex(index=list("ABC"), columns=list("XYZ"), fill_value=0)
        fig = go.Figure(go.Heatmap(z=grid.values, x=["X steady", "Y variable", "Z erratic"], y=["A", "B", "C"],
                                   text=grid.values, texttemplate="%{text}", colorscale="Blues", showscale=False))
        chart(fig.update_yaxes(autorange="reversed").update_layout(title="ABC x XYZ: number of products"), 300)
    with c2:   # how much stock is in each age band
        bands = ageing.groupby("age_band")["units"].sum().reindex(["0-30", "31-90", "91-180", "180+"], fill_value=0)
        chart(go.Figure(go.Bar(x=bands.index + " days", y=bands, marker_color=BLUE))
              .update_layout(title="Stock by age (FIFO)"), 300)

# ---- Tab 5: SAP values and the Excel workbook
with tabs[4]:
    st.markdown("Data stored in **SQL Server** in SAP-style tables: **MARA**, **MARC**, **VBAP**, **MSEG** "
                "(modelled on SAP using public data, not a real SAP extract).")
    st.subheader("Proposed safety stock (MARC-EISBE) and reorder point (MARC-MINBE)")
    st.dataframe(load("sap_marc_safety_stock_proposal.csv"), hide_index=True, width="stretch")
    excel = Path(__file__).parent / "excel" / "planning_workbook.xlsx"
    if excel.exists():
        st.download_button("Download the Excel planning workbook", excel.read_bytes(), "planning_workbook.xlsx")

# ---- Tab 6: the AI-drafted memo
with tabs[5]:
    memo = Path(__file__).parent / "ai_memo_example.md"
    st.markdown(memo.read_text(encoding="utf-8") if memo.exists() else "Run src/ai_assistant.py to create the memo.")
