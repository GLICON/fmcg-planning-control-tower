-- The fact table must have exactly one row per product per day (returns rows if not)
select product, calendar_date, count(*) as row_count
from {{ ref('fct_daily_flows') }}
group by product, calendar_date
having count(*) > 1