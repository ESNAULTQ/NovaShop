select produit_id
from {{ ref('dim_produit') }}
group by produit_id
having count(*) filter (where is_current) <> 1

