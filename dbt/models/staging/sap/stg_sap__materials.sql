-- One row per material, with its product group and plant (MARA + MARC)
select
    a.MATNR as product,
    a.SPART as product_group,
    a.MATKL as sub_group,
    c.WERKS as plant
from {{ source('sap', 'MARA') }} a
left join {{ source('sap', 'MARC') }} c on c.MATNR = a.MATNR