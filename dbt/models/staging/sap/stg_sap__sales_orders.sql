-- Sales order items (VBAP): one row per product per order date
select
    cast(ERDAT as date) as order_date,
    MATNR               as product,
    KWMENG              as ordered_units,
    BRGEW               as ordered_tonnes
from {{ source('sap', 'VBAP') }}