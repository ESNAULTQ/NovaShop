select
    f.vente_id,
    f.montant,
    f.quantite * p.prix as expected_amount
from {{ ref('fct_ventes') }} f
join {{ ref('dim_produit') }} p using (produit_sk)
where abs(f.montant - (f.quantite * p.prix)) > 0.01

