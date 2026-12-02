# Sécurité PostgreSQL

Le module `etl.security` crée de façon idempotente les rôles collectifs
`novashop_engineer` et `novashop_analyst`, rattache les comptes nominatifs définis
dans `.env`, puis applique le principe du moindre privilège.

- ingénieur : lecture/écriture sur les schémas métier OLTP et OLAP ;
- analyste : aucune connexion OLTP, lecture seule sur `olap` et `ops` ;
- Metabase : compte technique membre du groupe analyste, lecture seule OLAP.

Les commandes `make security-apply` et `make security-test` appliquent puis
testent ces règles avec de vraies connexions et des tentatives d'écriture.

Les identifiants nominatifs et mots de passe restent dans `.env` et ne sont jamais versionnés.
