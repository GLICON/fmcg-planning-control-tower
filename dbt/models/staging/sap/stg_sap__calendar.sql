-- Calendar: one row per day, with the year and month for reporting
select
    cast(calendar_date as date) as calendar_date,
    year(calendar_date)         as year,
    month(calendar_date)        as month
from {{ source('sap', 'dim_date') }}