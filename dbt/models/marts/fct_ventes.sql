{{
    config(
        materialized='incremental',
        unique_key='vente_id',
        incremental_strategy='delete+insert'
    )
}}

select
    v.vente_id,
    to_char(v.date_vente, 'YYYYMMDD')::integer as date_id,
    c.client_sk,
    p.produit_sk,
    v.client_id,
    v.produit_id,
    v.date_vente,
    v.quantite,
    v.montant,
    v.date_traitement as source_date_traitement
from {{ ref('stg_ventes') }} v
join {{ ref('dim_client') }} c
  on c.client_id = v.client_id
 and c.is_current
join {{ ref('dim_produit') }} p
  on p.produit_id = v.produit_id
 and p.is_current
{% if is_incremental() %}
where not exists (
    select 1 from {{ this }} existing where existing.vente_id = v.vente_id
)
{% endif %}

