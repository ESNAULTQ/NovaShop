{% snapshot snap_clients %}

{{
    config(
        target_schema='snapshots',
        unique_key='client_id',
        strategy='check',
        check_cols=[
            'nom', 'prenom', 'email', 'telephone', 'adresse', 'ville',
            'code_postal', 'date_naissance'
        ],
        invalidate_hard_deletes=True
    )
}}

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

{% endsnapshot %}

