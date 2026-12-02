with ordered as (
    select
        produit_id,
        valid_from,
        lag(valid_to) over (partition by produit_id order by valid_from) as previous_valid_to
    from {{ ref('dim_produit') }}
)
select *
from ordered
where previous_valid_to > valid_from

