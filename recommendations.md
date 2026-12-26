# Planning recommendations

Based on 1 Jan – 9 Aug 2023 data for 31 active products. Every figure comes from `outputs/`.

| # | Recommendation | Evidence | Owner |
|---|---|---|---|
| 1 | **Give ATWWP002K12P, MASR025K and MAR02K12P a fixed production slot** (at least every 2 weeks) | Fill rates 71.0%, 85.8% and 88.0%; production covered only 71.3%, 83.5% and 85.2% of orders. ATWWP002K12P was made about once every 30 days | Production planning |
| 2 | **Stop over-producing MAHS025K** until cover falls below 14 days | Production was 151.5% of orders, leaving 63.8 days of cover against a 2.9-day production cycle | Production planning |
| 3 | **Raise POV500M24P and MAP1K25P to safety-stock level** | Average stock 1,775 vs safety stock 1,934, and 14 vs 572 | Material planner |
| 4 | **Treat holiday weeks as special events in the forecast** | SOS005L04P dipped to 22,053 units in the Eid al-Adha week (to 5 Jul 2023) from 40–49k, stayed lower afterwards, and was over-forecast by 23.9% | Demand planning |
| 5 | **Plan S-group capacity for pre-Ramadan peaks** | Orders ran 2–3× normal on 5 and 14 Feb and 9–19 Mar 2023 across several S products at once | S&OP |
| 6 | **Use the blend forecast for weekly planning** | Lowest weekly error (25.8% vs 26.2% for the moving average) and half the over-forecast (+4.7% vs +10.4%) | Demand planning |
| 7 | **Clean the material master** | POP001L12P.1 had orders and goods movements but no material master record; 10 products have open demand but no production | Master data |

Proposed SAP values (safety stock MARC-EISBE, reorder point MARC-MINBE) are in `outputs/sap_marc_safety_stock_proposal.csv`.
