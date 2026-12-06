-- Product dimension: one row per product with its group, plant and status
-- Inactive = ordered but never made or delivered (discontinued)

-- 1. Total produced and delivered per product
with totals as (
    select product,
           sum(produced_units)  as produced_units,
           sum(delivered_units) as delivered_units
    from {{ ref('fct_daily_flows') }}
    group by product
)

-- 2. Add the status to each product
select
    m.product,
    m.product_group,
    m.sub_group,
    m.plant,
    case when t.produced_units = 0 and t.delivered_units <= 1 then 'Inactive'
         else 'Active' end as status
from {{ ref('stg_sap__materials') }} m
left join totals t on t.product = m.product