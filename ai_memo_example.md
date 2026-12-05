# Weekly Planning Memo: Production & Procurement

> Drafted by AI from the KPI tables only; every figure checked by Planner. (prompt in `outputs/ai_prompt.txt`).

> **Reviewer's note:** I checked every figure against `outputs/inventory_health.csv`, `forecast_accuracy_by_product.csv` and `demand_anomalies.csv`; all were correct. I changed the owner of actions 1 and 4 from Procurement to Production planning (these products are made in-house, so the 30-day lead time is the production cycle), replaced the AI's suggested cause for SOS005L04P with the post-Eid demand drop, and corrected the count of flagged products to 18.

## 1) Headline
Network fill rate held at 98.7% for Jan–Aug 2023, and 23 of 31 active products are healthy. The eight at-risk products are mostly in the MA and AT families: three are missing their service target, four are below safety stock and one is carrying too much stock.

## 2) Top 5 actions
1. **ATWWP002K12P (Production planning):** Schedule an extra production run now. Fill rate is 71.0%, stock is 154 against 415 safety stock, and it is only made about every 30 days. Production covers only 71.3% of orders.
2. **MASR025K (Production planning):** Raise output. Fill rate is 85.8%, production is 83.5% of orders and cover is 2.6 days. Possible cause: the forecast is badly off, with a bias of -51.5%.
3. **MAR02K12P (Production planning):** Close the gap between production (85.2% of orders) and demand. Fill rate is 88.0% even though stock (545) is above safety stock (417).
4. **MAP1K25P and MAC1K25P (Production planning):** Schedule runs to rebuild stock. MAP1K25P has 14 units against 572 safety stock (1.4 days cover, made about every 30 days). MAC1K25P has 18 against 71 (made about every 13 days).
5. **MAHS025K (Production planning):** Cut production. It is running at 151.5% of orders, with 2,670 units in stock against 173 safety stock (63.8 days cover).

Also: POV500M24P (1.6 days cover) and POV005L04P (1.9 days cover) are both below safety stock, so Production should top them up.

## 3) Forecast watch-list
- **SOS005L04P:** The largest volume at 121,284 units, with +23.9% bias. Possible cause: demand dropped after Eid al-Adha (late June) and stayed lower, while the forecast still reflects June levels.
- **MASR025K:** The worst accuracy, with WAPE of 51.5% and bias of -51.5%. This links to action 2.
- **POP001L12P (-37.5%), SOS003L04P (+35.9%), POV005L04P (+33.9%):** Large bias in both directions. POV005L04P is also low on cover.
- 18 products are flagged "Drifting - review" in total; the other 13 are lower-volume and should be reviewed before next week's run.

## 4) Questions
**For Sales:**
- Were the SOS005L04P and SOS001L12P spikes on 5 and 14 Feb and 9 and 12 Mar promotions? Will they repeat?
- Was the SOS001L12P drop on 14 Jan (-12,325 units) a lost-sales event or an order shifted to another week?
- What drove the POP001L12P spike on 1 Feb (12,016 units ordered)?

**For the plant:**
- Why is MAR02K12P producing only 85.2% of orders when it has stock above safety stock?
- Can capacity freed up from MAHS025K be moved to MASR025K?
- Can the 30-day production cycle on ATWWP002K12P and MAP1K25P be shortened?