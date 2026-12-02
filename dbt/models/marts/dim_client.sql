select
    md5(concat_ws('|', client_id::text, dbt_valid_from::text)) as client_sk,
    client_id,
    nom,
    prenom,
    email,
    telephone,
    adresse,
    ville,
    code_postal,
    date_naissance,
    updated_at as source_updated_at,
    date_traitement as source_date_traitement,
    dbt_valid_from as valid_from,
    dbt_valid_to as valid_to,
    (dbt_valid_to is null) as is_current
from {{ ref('snap_clients') }}

