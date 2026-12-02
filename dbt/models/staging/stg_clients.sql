select
    client_id,
    nom,
    prenom,
    email,
    telephone,
    adresse,
    ville,
    code_postal,
    date_naissance,
    updated_at,
    date_traitement
from {{ source('oltp', 'clients') }}

