select
    md5(categorie_id::text) as categorie_sk,
    categorie_id,
    libelle,
    updated_at,
    date_traitement
from {{ ref('stg_categories') }}

