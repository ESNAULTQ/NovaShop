with ordered as (
    select
        client_id,
        valid_from,
        lag(valid_to) over (partition by client_id order by valid_from) as previous_valid_to
    from {{ ref('dim_client') }}
)
select *
from ordered
where previous_valid_to > valid_from

