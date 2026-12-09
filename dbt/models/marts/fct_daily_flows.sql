-- Fact table: one row per product per day with orders, production, factory issues and deliveries.
-- Every product gets a row for every day, so days with no activity show 0.

-- 1. Total orders per product per day
with orders as (
    select product, order_date,
           sum(ordered_units)  as ordered_units,
           sum(ordered_tonnes) as ordered_tonnes
    from {{ ref('stg_sap__sales_orders') }}
    group by product, order_date
),

-- 2. Total of each movement type per product per day
movements as (
    select product, posting_date,
           sum(case when movement_type = '101' then quantity else 0 end) as produced_units,
           sum(case when movement_type = '311' then quantity else 0 end) as issued_units,
           sum(case when movement_type = '601' then quantity else 0 end) as delivered_units
    from {{ ref('stg_sap__goods_movements') }}
    group by product, posting_date
)

-- 3. Every day x every product, then add the totals (0 when nothing happened)
select
    d.calendar_date,
    p.product,
    round(coalesce(o.ordered_units, 0), 0)   as ordered_units,
    coalesce(o.ordered_tonnes, 0)            as ordered_tonnes,
    round(coalesce(m.produced_units, 0), 0)  as produced_units,
    round(coalesce(m.issued_units, 0), 0)    as issued_units,
    round(coalesce(m.delivered_units, 0), 0) as delivered_units
from {{ ref('stg_sap__calendar') }} d
cross join {{ ref('stg_sap__materials') }} p
left join orders o    on o.product = p.product and o.order_date = d.calendar_date
left join movements m on m.product = p.product and m.posting_date = d.calendar_date