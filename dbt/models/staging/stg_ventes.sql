select
    vente_id,
    date_vente,
    client_id,
    produit_id,
    quantite,
    montant,
    date_traitement
from {{ source('oltp', 'ventes') }}

