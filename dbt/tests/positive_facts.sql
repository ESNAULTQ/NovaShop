select *
from {{ ref('fct_ventes') }}
where quantite <= 0 or montant < 0

