select
    produit_id,
    libelle,
    categorie_id,
    prix,
    updated_at,
    date_traitement
from {{ source('oltp', 'produits') }}

