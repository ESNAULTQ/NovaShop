# NovaShop — guide d'exécution du Jour 3

## 1. Objectif et état de départ

Le Jour 3 transforme la chaîne validée aux Jours 1 et 2 en service exploitable : orchestration, alertes, séparation des droits, sauvegardes restaurables, indicateurs de service et recette finale reproductible.

État requis au démarrage :

- les services `postgres-oltp` et `postgres-olap` sont sains ;
- la gate du Jour 2 est verte : OLTP `9/550/85/5000`, OLAP `9/595/95/5000` ;
- `make test` et `make dbt-test` réussissent ;
- `.env` existe localement et n'est pas versionné ;
- aucun secret n'est inscrit dans Git, les logs ou les commandes documentées.

## 2. Données nécessaires avant l'exécution

| Élément | Attendu | Sans cet élément |
|---|---|---|
| Slack | webhook de test ou connexion Airflow équivalente | Le callback peut être testé par mock, mais pas la réception réelle |
| Comptes | identifiant nominatif engineer et identifiant nominatif analyst | Les rôles collectifs seront testables, mais les comptes définitifs resteront en attente |
| Dashboard | confirmation de Metabase | Les vues de métriques seront créées, mais l'interface ne sera pas déclarée définitive |
| SLA | validation des cibles et de la fenêtre de support | Les valeurs restent une baseline de démonstration |

Les mots de passe et le webhook sont saisis uniquement dans `.env`. Ils ne doivent jamais être copiés dans un ticket, un log ou un document versionné.

## 3. Déroulé horaire

| Créneau | Bloc | Résultat attendu |
|---|---|---|
| 09:00–09:20 | Préflight | Docker, espaces disque, variables et gates J1/J2 contrôlés |
| 09:20–11:00 | Airflow et alerte | DAG visible, planifié, exécution verte et erreur contrôlée notifiée |
| 11:00–12:00 | Sécurité | Rôles, comptes et matrice de permissions validés |
| 13:00–14:15 | Sauvegardes | Dumps complet/partiel produits et planification active |
| 14:15–15:15 | Observabilité | Métriques publiées et dashboard minimal alimenté |
| 15:15–16:00 | Restaurations | Restaurations complète/partielle validées dans des cibles temporaires |
| 16:00–17:00 | Recette finale | Chaîne rejouée dans un projet Docker isolé, documentation clôturée |

## 4. Préflight — gate d'entrée

Commandes de contrôle :

```bash
docker compose ps
make counts
make olap-counts
make test
make dbt-test
docker system df
```

Critères : bases saines, cardinalités conformes, 15 tests Python et 55 tests dbt verts, espace suffisant pour les images et deux sauvegardes. Une erreur de préflight bloque uniquement l'étape dépendante et doit être inscrite dans `logs/project_history.csv`.

## 5. J3.1–J3.2 — Airflow, journalisation et Slack

### Fichiers à produire

- `Dockerfile.airflow` avec une version Airflow figée ;
- services Compose `airflow-db`, `airflow-init`, `airflow-apiserver`, `airflow-scheduler` et `airflow-dag-processor` ;
- `airflow/dags/novashop_pipeline.py` ;
- callback d'échec testé sans exposer le webhook ;
- tests d'import et de structure du DAG.

### Graphe cible

```text
preflight
  -> load_oltp
  -> dbt_snapshot
  -> dbt_build
  -> dbt_test
  -> publish_metrics
```

`load_oltp` réutilise le pipeline transactionnel existant. Le lot est un paramètre contrôlé du DAG, avec `lot2` comme valeur locale de démonstration. Les tâches ont deux tentatives au maximum, avec cinq minutes entre les tentatives. Le DAG est planifié quotidiennement en Europe/Paris et reste déclenchable manuellement.

### Validation

1. charger le DAG sans erreur d'import ;
2. vérifier le graphe et l'ordre des dépendances ;
3. lancer une exécution idempotente réussie ;
4. déclencher une tâche de test dédiée qui échoue avant toute écriture ;
5. vérifier que Slack contient environnement, `dag_id`, `task_id`, tentative, heure et lien de log ;
6. désactiver immédiatement le mode d'échec contrôlé.

## 6. J3.3 — rôles et comptes PostgreSQL

### Modèle cible

| Identité | OLTP | OLAP | Administration |
|---|---|---|---|
| rôle `novashop_engineer` | lecture/écriture nécessaires | lecture/écriture nécessaires | pas de superutilisateur, pas de création de rôle |
| rôle `novashop_analyst` | aucune connexion | lecture seule | aucune création, écriture ou suppression |
| utilisateur engineer | membre de `novashop_engineer` | membre de `novashop_engineer` | nominatif |
| utilisateur analyst | absent de l'OLTP | membre de `novashop_analyst` | nominatif |

Le script SQL est idempotent. Les mots de passe sont fournis à `psql` par variables et ne figurent pas dans le fichier SQL.

### Matrice de recette

| Test | Engineer | Analyst |
|---|---:|---:|
| Connexion OLTP | PASS | REFUSÉ |
| SELECT OLTP | PASS | REFUSÉ |
| INSERT/UPDATE contrôlé OLTP dans une transaction annulée | PASS | REFUSÉ |
| Connexion et SELECT OLAP | PASS | PASS |
| INSERT/CREATE/DROP OLAP dans une transaction annulée | PASS | REFUSÉ |
| Lecture des futures tables OLAP | PASS | PASS |

## 7. J3.4–J3.5 — sauvegardes et planification

### Politique initiale

- sauvegarde complète OLAP au format custom chaque jour à 02:00 ;
- sauvegarde du schéma `snapshots` toutes les six heures ;
- rétention locale de 30 jours ;
- fichiers nommés en UTC et écrits sous `backups/full/` ou `backups/snapshots/` ;
- `.pgpass` généré au démarrage du conteneur de sauvegarde avec permission `0600` ;
- journal sans mot de passe, avec début, fin, durée, taille, statut et empreinte SHA-256.

La planification réside dans un conteneur dédié, pas dans le cron de l'hôte. Cela garde l'environnement reproductible et évite de modifier la machine de travail.

### Preuves attendues

- un dump complet non vide et vérifiable par `pg_restore --list` ;
- un dump partiel ne contenant que le schéma `snapshots` ;
- deux planifications distinctes visibles ;
- aucune chaîne de mot de passe dans la commande du processus ou les logs.

## 8. J3.6–J3.7 — métriques et dashboard

Le DAG publie dans un schéma OLAP `ops` des métriques calculées depuis `etl_log.csv`, les tables OLAP et le journal de sauvegarde. Les données personnelles et le contenu des lignes rejetées sont exclus.

| Tuile | Mesure | Cible initiale |
|---|---|---|
| Fraîcheur | âge de la dernière exécution réussie | < 24 h après arrivée du lot |
| Réussite | exécutions réussies / terminées sur 30 jours | ≥ 99 % |
| Durée | durée totale du DAG | < 10 min |
| Qualité | rejets / lignes traitées | < 1 % |
| Alertes | erreurs ouvertes et dernière notification | 0 erreur non prise en charge |
| Sauvegardes | sauvegardes réussies / planifiées | 100 % |
| Restaurabilité | âge du dernier test réussi | ≤ 30 jours |

Metabase se connecte uniquement avec le rôle analyste. Les cibles sont présentées comme SLO de démonstration tant qu'elles ne sont pas validées par un responsable métier ; elles ne doivent pas être appelées SLA contractuel avant cette validation.

## 9. J3.8 — restauration contrôlée

Les restaurations utilisent exclusivement les bases temporaires explicites `novashop_restore_full_test` et `novashop_restore_snapshots_test`. Avant création ou suppression, le script confirme leur nom exact et refuse toute autre cible.

Contrôles :

- dump complet : schémas présents, cardinalités OLAP `9/595/95/5000`, requête de lecture réussie ;
- dump snapshots : 595 versions client et 95 versions produit ;
- compte rendu avec heure, dump, empreinte, cible, durée et résultat ;
- suppression des deux bases temporaires après capture des preuves.

## 10. J3.9–J3.11 — recette finale isolée

La recette depuis zéro ne détruit pas les volumes de travail. Elle utilise un projet Compose et des ports dédiés, par exemple :

```bash
COMPOSE_PROJECT_NAME=novashop_recipe \
OLTP_PORT=56432 \
OLAP_PORT=56433 \
docker compose up -d postgres-oltp postgres-olap
```

Séquence de recette :

1. lot 1 et contrôles `500/80/8/0` ;
2. snapshots lot 1 et build OLAP ;
3. lot 2, snapshots et build ;
4. contrôles `595/95/9/5000` ;
5. relance lot 2 et dbt, sans nouvelle ligne ;
6. exécution par Airflow ;
7. test de l'alerte, des rôles, des sauvegardes et de la restauration ;
8. arrêt puis suppression des seuls volumes du projet `novashop_recipe`.

## 11. Définition de terminé

Le Jour 3 est terminé seulement si :

- le DAG planifié et une exécution manuelle sont verts ;
- une alerte réelle a été reçue ou l'absence d'accès Slack est explicitement acceptée comme écart ;
- la matrice de permissions est entièrement conforme ;
- les deux sauvegardes et leurs restaurations sont prouvées ;
- le dashboard affiche les sept indicateurs avec des données mesurées ;
- la recette isolée depuis zéro et la relance idempotente réussissent ;
- README, runbook, décisions, suivi et journal projet sont à jour ;
- aucun secret n'est présent dans Git et aucun blocage critique ne reste ouvert.
