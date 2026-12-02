select
    categorie_id,
    libelle,
    updated_at,
    date_traitement
from {{ source('oltp', 'categories') }}

