with bounds as (
    select min(date_vente) as first_date, max(date_vente) as last_date
    from {{ ref('stg_ventes') }}
),
calendar as (
    select generated_date::date as full_date
    from bounds
    cross join lateral generate_series(first_date, last_date, interval '1 day') as generated_date
)
select
    to_char(full_date, 'YYYYMMDD')::integer as date_id,
    full_date,
    extract(year from full_date)::integer as year,
    extract(quarter from full_date)::integer as quarter,
    extract(month from full_date)::integer as month,
    extract(day from full_date)::integer as day_of_month,
    extract(isodow from full_date)::integer as iso_day_of_week,
    trim(to_char(full_date, 'Day')) as day_name
from calendar

