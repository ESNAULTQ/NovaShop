# Dashboard Metabase

Metabase possède une base applicative PostgreSQL distincte et se connecte à
l'OLAP avec le compte technique `METABASE_OLAP_USERNAME`, membre du rôle
`novashop_analyst` en lecture seule.

`make metabase-up` démarre l'interface sur `http://localhost:3000` et
`make metabase-provision` crée de façon idempotente la source `NovaShop OLAP`,
le dashboard `NovaShop — Supervision Jour 3` et ses sept indicateurs.

Les métriques exposées excluent les données personnelles et le contenu des rejets.
