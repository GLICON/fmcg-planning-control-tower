-- Goods movements (MSEG): 101 = production, 311 = factory issue, 601 = delivery
select
    cast(BUDAT_MKPF as date) as posting_date,
    MATNR                    as product,
    BWART                    as movement_type,
    MENGE                    as quantity
from {{ source('sap', 'MSEG') }}