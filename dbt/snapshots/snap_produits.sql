{% snapshot snap_produits %}

{{
    config(
        target_schema='snapshots',
        unique_key='produit_id',
        strategy='check',
        check_cols=['libelle', 'categorie_id', 'prix'],
        invalidate_hard_deletes=True
    )
}}

select
    produit_id,
    libelle,
    categorie_id,
    prix,
    updated_at,
    date_traitement
from {{ source('oltp', 'produits') }}

{% endsnapshot %}

