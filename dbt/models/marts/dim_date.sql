-- Date dimension: one row per day
select calendar_date, year, month
from {{ ref('stg_sap__calendar') }}