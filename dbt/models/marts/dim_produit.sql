select
    md5(concat_ws('|', produit_id::text, dbt_valid_from::text)) as produit_sk,
    md5(categorie_id::text) as categorie_sk,
    produit_id,
    libelle,
    categorie_id,
    prix,
    updated_at as source_updated_at,
    date_traitement as source_date_traitement,
    dbt_valid_from as valid_from,
    dbt_valid_to as valid_to,
    (dbt_valid_to is null) as is_current
from {{ ref('snap_produits') }}

