# NovaShop — preuves de livraison

Ce dossier rassemble les preuves visuelles de la recette finale du projet. Les
captures ont été réalisées sur l'environnement local de démonstration le
2 décembre 2026. Elles ne contiennent ni mot de passe, ni webhook, ni contenu de
fichier `.env`.

## 1. Orchestration Airflow

![Exécution finale Airflow](preuves/jour3/01_airflow_pipeline_success.png)

**Résultat démontré :** le run `day3_final_20261202T1415` du DAG
`novashop_pipeline` est en succès. Les tâches `preflight`, `load_oltp`,
`dbt_snapshot`, `dbt_build`, `dbt_test` et `publish_metrics` sont toutes vertes.

## 2. Alerte Slack contrôlée

![Alerte Slack contrôlée](preuves/jour3/02_slack_alert_controlled.png)

**Résultat démontré :** le canal `#novashop-alerts` reçoit les informations
nécessaires au diagnostic. La seconde alerte provient du DAG de test
`novashop_alert_test`, tâche `controlled_failure`, qui échoue volontairement
avant toute écriture métier.

> Avant publication dans un dépôt public, la barre latérale Slack doit être
> recadrée ou anonymisée afin de masquer les identités personnelles.

## 3. Dashboard Metabase

![Dashboard Metabase](preuves/jour3/03_metabase_dashboard.png)

**Résultat démontré :** les sept indicateurs sont alimentés : fraîcheur,
réussite, durée moyenne, rejets, erreurs, sauvegardes et dernier test de
restauration. Les objectifs présentés sont des SLO de démonstration et non un SLA
contractuel.

## 4. Tests Python et dbt

![Tests Python](preuves/jour3/04_python_dbt_tests1.png)

![Tests dbt](preuves/jour3/04_python_dbt_tests2.png)

**Résultat démontré :** 8 tests unitaires et 7 tests d'intégration Python sont
réussis, ainsi que les 55 tests dbt (`PASS=55`, `WARN=0`, `ERROR=0`).

## 5. Matrice de permissions PostgreSQL

![Permissions PostgreSQL](preuves/jour3/05_postgresql_permissions.png)

**Résultat démontré :** l'ingénieur dispose des accès nécessaires sur OLTP et
OLAP ; l'analyste est absent de l'OLTP et en lecture seule sur l'OLAP ; le compte
Metabase est également limité à la lecture.

## 6. Sauvegardes et restaurations

![Sauvegardes et restaurations](preuves/jour3/06_backup_restore.png)

**Résultat démontré :** le planificateur est sain. Les sauvegardes `full` et
`snapshots`, puis les restaurations complète et partielle, portent toutes le
statut `SUCCESS` et disposent d'une empreinte SHA-256.

## 7. Recette isolée et idempotence

![Recette isolée](preuves/jour3/07_isolated_recipe.png)

**Résultat démontré :** la recette exécutée depuis zéro valide les 66 ressources
dbt, les cardinalités du lot 1 (`8/500/80/0`), de l'OLTP
(`9/550/85/5000`) et de l'OLAP (`9/595/95/655/5000`). La relance est idempotente
et les conteneurs, volumes et réseau temporaires `novashop_recipe` sont ensuite
supprimés.

## Synthèse

| Domaine | Résultat |
|---|---|
| Airflow | 6 tâches en succès sur le run final |
| Slack | Alerte contrôlée reçue avec le contexte attendu |
| Metabase | 7 indicateurs alimentés |
| Python | 15 tests réussis |
| dbt | 55 tests réussis |
| Sécurité | Matrice engineer/analyst/Metabase conforme |
| Sauvegarde | Full, snapshots et restaurations en succès |
| Recette | Cardinalités conformes et idempotence validée |
