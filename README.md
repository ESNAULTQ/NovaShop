# NovaShop

Chaîne de données pédagogique : fichiers CSV → PostgreSQL OLTP → dbt/PostgreSQL OLAP, orchestrée par Airflow.

## Prérequis

- Docker avec le plugin Compose v2 ;
- Make ;
- ports locaux `55432` et `55433` disponibles, ou valeurs adaptées dans `.env`.

## Démarrage du Jour 1

```bash
cp .env.example .env
# Adapter uniquement les valeurs locales de .env.
make build
make up
make test-unit
make load-lot1
make counts
make test-integration
```

Le fichier `.env` présent dans cet environnement contient uniquement des identifiants de développement et est ignoré par Git.

Résultat attendu après le lot 1 :

| Table | Lignes |
|---|---:|
| `oltp.categories` | 8 |
| `oltp.clients` | 500 |
| `oltp.produits` | 80 |
| `oltp.ventes` | 0 |

Relancer `make load-lot1` doit conserver les mêmes cardinalités. Le journal est écrit dans `logs/etl_log.csv` et les lignes invalides dans `rejets/<lot>/`.

## Jour 2 — historisation et OLAP

L'état du lot 1 doit être capturé avant tout chargement du lot 2 :

```bash
make setup-fdw
make dbt-debug
make dbt-snapshot
make dbt-build
make load-lot2
make dbt-snapshot
make dbt-build
make olap-counts
make test
```

`setup-fdw` crée un utilisateur OLTP en lecture seule et expose ses quatre tables dans le schéma OLAP `oltp_source`. Les mots de passe restent fournis par `.env` et ne sont pas inscrits dans le code.

Résultat attendu après le lot 2 : 595 versions client, 95 versions produit, 9 catégories et 5 000 ventes. Relancer le lot 2, les snapshots et le build dbt doit conserver ces cardinalités.

## Jour 3 — exploitation

Générer les secrets techniques manquants, puis démarrer les services :

```bash
make day3-secrets
make security-apply
make security-test
make airflow-init
make airflow-up
make backup-up
make metabase-up
make metabase-provision
```

- Airflow : `http://localhost:8080`, DAG `novashop_pipeline`, planifié chaque jour à 06:00 Europe/Paris ;
- Metabase : `http://localhost:3000`, dashboard `NovaShop — Supervision Jour 3` ;
- sauvegardes : complète à 02:00, schéma `snapshots` toutes les six heures, rétention 30 jours ;
- Slack : les échecs définitifs sont envoyés au webhook configuré dans `.env`.

Les identifiants des interfaces restent exclusivement dans `.env`. Pour vérifier
l'exploitation sans afficher les secrets :

```bash
make airflow-dags
make backup-full
make backup-snapshots
make restore-test
make metabase-provision
make recipe-day3
```

`make recipe-day3` utilise les ports 56432/56433 et le projet
`novashop_recipe`, puis supprime uniquement ses volumes temporaires après la
recette. Le runbook détaillé est disponible dans
[RUNBOOK_EXPLOITATION.md](docs/RUNBOOK_EXPLOITATION.md).

## Journaux

- `logs/etl_log.csv` est généré localement et détaille chaque traitement de fichier ;
- `logs/project_history.csv` est versionné et conserve les jalons du projet avec les statuts `SUCCESS`, `PASS` ou `ERROR`.

Dans le journal projet, `SUCCESS` signifie qu'une action s'est terminée correctement, `PASS` qu'un contrôle a été validé et `ERROR` qu'une exécution a échoué. Chaque nouvelle exécution significative doit être ajoutée en fin de fichier. Aucun secret ni aucune donnée personnelle ne doit y être inscrit.

La conservation locale des rejets et événements ETL est limitée à 30 jours.
`make privacy-audit` simule la purge ; `make privacy-purge` l'applique pendant
une fenêtre sans chargement. La procédure complète est documentée dans
[RGPD_MAINTENANCE.md](docs/RGPD_MAINTENANCE.md).

## Commandes

Exécuter `make help` pour afficher les commandes disponibles. `make down` arrête les conteneurs mais conserve les volumes PostgreSQL.

## Documentation

- [Plan des trois jours](docs/PLAN_3_JOURS.md)
- [Guide d'exécution du Jour 3](docs/JOUR_3_EXECUTION.md)
- [Configuration des accès du Jour 3](docs/CONFIGURATION_ACCES_JOUR_3.md)
- [Runbook d'exploitation](docs/RUNBOOK_EXPLOITATION.md)
- [Procédure RGPD et maintenance](docs/RGPD_MAINTENANCE.md)
- [Preuves de livraison](docs/PREUVES_LIVRAISON.md)
- [Suivi d'avancement](docs/SUIVI_PROJET.md)
- [Décisions techniques](docs/DECISIONS_TECHNIQUES.md)

## Sécurité

Ne jamais committer `.env`, `.pgpass`, sauvegardes, logs, rejets ou webhooks. Les identifiants fournis ici sont strictement locaux ; ils devront être remplacés pour tout autre environnement.
