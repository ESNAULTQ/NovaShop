select client_id
from {{ ref('dim_client') }}
group by client_id
having count(*) filter (where is_current) <> 1

