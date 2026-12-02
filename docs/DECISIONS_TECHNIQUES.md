# NovaShop — détails techniques et journal de décisions

## 1. Périmètre et sources

Ce document décrit la baseline technique issue du brief et de l'audit initial. Toute modification structurante doit ajouter une entrée au registre ADR de la section 11 au lieu d'effacer l'historique de la décision.

Sources analysées :

- `Brief_NovaShop.pdf` ;
- `lot1/categories.csv`, `lot1/clients.csv`, `lot1/produits.csv` ;
- `lot2/categories.csv`, `lot2/clients.csv`, `lot2/produits.csv`, `lot2/ventes.csv`.

## 2. Inventaire réel des données

| Fichier | Lignes physiques | Clés uniques | Observations |
|---|---:|---:|---|
| lot1/categories.csv | 8 | 8 | Aucun doublon, aucun libellé vide |
| lot1/clients.csv | 502 | 500 | 2 doublons exacts, 10 téléphones vides, 37 codes postaux commençant par `0` |
| lot1/produits.csv | 80 | 80 | Prix positifs et catégories existantes |
| lot2/categories.csv | 9 | 9 | 1 nouvelle catégorie et 1 libellé renommé |
| lot2/clients.csv | 553 | 550 | 3 doublons exacts, 10 téléphones vides, 10 e-mails en majuscules, 39 codes postaux commençant par `0` |
| lot2/produits.csv | 85 | 85 | 5 nouveaux produits et 10 recatégorisations |
| lot2/ventes.csv | 5 000 | 5 000 | Dates du 2024-01-15 au 2025-10-30 ; contrôles de FK, quantité et montant conformes |

Comparaison des états dédupliqués :

- clients : 50 nouveaux ; 40 changements d'adresse et 5 corrections de nom à historiser ;
- les variations supplémentaires observées sur 9 e-mails existants sont de la casse uniquement et disparaissent après mise en minuscules ;
- catégories : ajout de l'ID 9 et renommage du libellé de l'ID 7 ;
- produits : IDs 81 à 85 ajoutés et 10 produits existants recatégorisés ;
- ventes : total source de 746 503,79, sans incohérence supérieure à la tolérance de 0,01 avec le prix courant du lot 2.

## 3. Stack initiale

| Besoin | Choix initial | Motif |
|---|---|---|
| Environnement | Docker Compose | Reproductibilité et isolation locale |
| Bases | Deux services PostgreSQL séparés, OLTP et OLAP | Isolation claire des droits et sauvegardes |
| ETL 1 | Python 3 + pandas + pilote PostgreSQL | Transformations tabulaires lisibles et chargement transactionnel |
| Entrepôt | dbt Core 1.9.1 + dbt-postgres 1.9.0 | Snapshots, modèles, tests et incrémental demandés |
| Orchestration | Airflow | Exigence du brief, dépendances et callbacks d'erreur |
| Tests Python | pytest | Tests unitaires et d'intégration automatisables |
| Sauvegardes | `pg_dump` / `pg_restore` + cron + `.pgpass` | Outils PostgreSQL natifs et absence de secret en commande |
| Dashboard SLA | Metabase, sous réserve de validation | Mise en place rapide sur PostgreSQL et dashboard partageable |

Les versions Python sont figées dans `requirements.txt` et PostgreSQL dans `compose.yaml`. Ne pas utiliser de tag Docker `latest`.

## 4. Arborescence cible

```text
novashop/
├── airflow/dags/
├── config/
├── dbt/
│   ├── models/{staging,marts}/
│   ├── snapshots/
│   └── tests/
├── docs/
├── etl/
│   ├── extract/
│   ├── transform/
│   ├── load/
│   └── logging/
├── infra/{postgres,backup}/
├── lot1/
├── lot2/
├── rejets/              # généré, ignoré par Git hors exemple anonymisé
├── logs/                # généré, ignoré par Git
├── tests/{unit,integration}/
├── .env.example
├── .gitignore
├── compose.yaml
└── README.md
```

## 5. Contrat ETL 1

### Ordre de chargement

Pour chaque lot : `categories` → `clients` → `produits` → `ventes`. Les trois référentiels du lot représentent leur état complet ; les ventes restent un flux en insertion seule.

### Lecture et normalisation

- forcer tous les identifiants et `code_postal` en texte à la lecture ; convertir ensuite les IDs en entiers après validation ;
- supprimer les espaces en début/fin et réduire les espaces internes des textes ;
- `nom = upper(nom)` et prénom avec initiale majuscule ;
- e-mail nettoyé puis mis en minuscules avant validation ;
- téléphone vide transformé en `NULL` ;
- prix et montant convertis avec `Decimal`, jamais avec une comparaison flottante ;
- `updated_at` reste la valeur du fichier et `date_traitement` est calculée une fois au début du traitement du fichier.

### Déduplication

Dédupliquer chaque état sur sa clé métier en conservant le `updated_at` maximal. En cas d'égalité :

- si les lignes sont identiques, en conserver une ;
- si les valeurs métier diffèrent, rejeter les lignes ambiguës avec le motif `duplicate_same_timestamp_conflict` plutôt que choisir silencieusement.

### Validation et rejets

Un rejet conserve : `date_traitement`, `lot`, `fichier_entree`, `numero_ligne`, `motif`, puis toutes les colonnes source. Les motifs sont stables et exploitables, par exemple `invalid_email`, `invalid_postal_code`, `unknown_category`, `amount_mismatch`.

Chemin proposé : `rejets/<lot>/<nom_fichier>_rejets_<horodatage>.csv`.

Chaque fichier est chargé dans une transaction distincte. Une erreur technique déclenche un rollback de ce fichier, un log `error` et un code de sortie non nul. Les erreurs de qualité au niveau ligne n'annulent pas les lignes valides.

### Upserts

- catégories, clients, produits : `INSERT ... ON CONFLICT (id) DO UPDATE`, uniquement si le `updated_at` entrant est supérieur ou égal à l'existant ;
- ventes : `INSERT ... ON CONFLICT (vente_id) DO NOTHING` ;
- toujours fournir explicitement les colonnes ;
- journaliser le nombre de lignes lues, valides, rejetées, insérées, mises à jour et ignorées dans le message détaillé.

## 6. Schéma OLTP proposé

Types à ajuster seulement si le profilage automatisé révèle une longueur supérieure.

### `clients`

| Colonne | Type | Règle |
|---|---|---|
| client_id | bigint | PK, positif |
| nom | varchar(100) | non nul, non vide |
| prenom | varchar(100) | non nul, non vide |
| email | varchar(254) | non nul |
| telephone | varchar(30) | nullable |
| adresse | varchar(255) | non nul |
| ville | varchar(100) | non nul |
| code_postal | char(5) | regex cinq chiffres |
| date_naissance | date | non nulle |
| updated_at | timestamp | valeur source, non nulle |
| date_traitement | timestamptz | non nulle |

### `categories`

`categorie_id bigint PK`, `libelle varchar(150) NOT NULL`, `updated_at timestamp NOT NULL`, `date_traitement timestamptz NOT NULL`, avec contrôle `trim(libelle) <> ''`.

### `produits`

`produit_id bigint PK`, `libelle varchar(200) NOT NULL`, `categorie_id bigint FK`, `prix numeric(12,2) > 0`, `updated_at timestamp NOT NULL`, `date_traitement timestamptz NOT NULL`.

### `ventes`

`vente_id bigint PK`, `date_vente date NOT NULL`, `client_id bigint FK`, `produit_id bigint FK`, `quantite integer > 0`, `montant numeric(14,2) >= 0`, `date_traitement timestamptz NOT NULL`.

Index secondaires : clés étrangères de `produits` et `ventes`, ainsi que `ventes(date_vente)`. La cohérence `montant = quantite × prix` reste dans l'ETL car elle dépend d'une autre table.

## 7. Modèle OLAP et historisation

### Accès inter-bases

Les services OLTP et OLAP étant séparés, l'OLAP utilise `postgres_fdw` pour exposer les quatre tables OLTP dans le schéma `oltp_source`. La connexion distante emploie `novashop_dbt_reader`, qui possède uniquement `CONNECT`, `USAGE` et `SELECT` côté OLTP. Le test réel confirme que `SELECT` réussit et qu'`INSERT` est refusé. Les secrets sont fournis par `.env` et injectés lors de `make setup-fdw`.

### Snapshots dbt

- `snap_clients` : `unique_key=client_id`, stratégie `check`, colonnes métier normalisées ;
- `snap_produits` : `unique_key=produit_id`, stratégie `check`, colonnes métier normalisées ;
- exclure `date_traitement` et `updated_at` de `check_cols` afin qu'une relance ou un changement purement technique ne crée pas de version ;
- exécuter les snapshots immédiatement après chaque lot et avant tout chargement du lot suivant.

### Dimensions

- `dim_client` : une ligne par version, `client_sk` stable et unique, attributs métier, `valid_from`, `valid_to`, `is_current` ;
- `dim_produit` : même structure avec `produit_sk` et rattachement à `dim_categorie` ;
- `dim_categorie` : type 1, une ligne par `categorie_id`, libellé courant ;
- `dim_date` : une ligne par jour entre les dates minimale et maximale des ventes, avec année, trimestre, mois et jour de la semaine.

Les clés de substitution sont produites de façon déterministe par dbt à partir de la clé métier et du début de validité. Cela évite leur changement lors d'un rebuild.

### Table de faits

`fct_ventes` contient une ligne par `vente_id`, les mesures `quantite` et `montant`, `date_id`, `client_sk`, `produit_sk` et, si utile au contrôle, les clés métier source.

Conformément au brief, le chargement relie chaque vente à la version courante du client et du produit au moment du build. Le modèle est incrémental sur `vente_id` et utilise une stratégie qui empêche les doublons.

### Tests dbt minimaux

- unicité et non-nullité des clés métier et de substitution ;
- relations entre fait et dimensions, puis produit et catégorie ;
- valeurs acceptées de `is_current` ;
- une seule version courante par clé métier ;
- `valid_to > valid_from` et absence de chevauchement des périodes ;
- quantités positives, prix positifs et montants cohérents ;
- cardinalités attendues après chaque lot.

## 8. Journalisation et orchestration

### `etl_log.csv`

Colonnes imposées :

```text
date_traitement,pipeline,etape,fichier_entree,cible,
heure_debut,heure_fin,duree_s,lignes_traitees,lignes_rejetees,statut,message
```

Écriture append-only et protégée contre deux écritures concurrentes. `statut` vaut uniquement `ok`, `skip` ou `error`. Le message ne contient ni secret ni donnée personnelle.

Lors d'une exécution orchestrée ou locale, `pipeline` vaut le `dag_id`
`novashop_pipeline` et `etape` vaut le `task_id` `load_oltp`. Une ligne reste
écrite pour chaque fichier ; `fichier_entree` et `cible` identifient le
sous-traitement catégories, clients, produits ou ventes.

### `project_history.csv`

Le fichier versionné `logs/project_history.csv` historise les jalons transverses du projet sans remplacer le journal ETL. Une ligne correspond à une exécution ou à un contrôle significatif et utilise l'un des statuts suivants :

- `SUCCESS` : l'action demandée s'est terminée correctement ;
- `PASS` : une vérification ou un test a satisfait son critère d'acceptation ;
- `ERROR` : l'exécution a échoué et nécessite une analyse ou une correction.

Le fichier est append-only. Les champs `message` et `preuve` doivent rester synthétiques et ne contenir ni secret ni donnée personnelle. Aucun événement `ERROR` n'est ajouté artificiellement : il est enregistré uniquement lorsqu'un échec réel survient.

### DAG Airflow

Découpage retenu :

```text
preflight
  -> load_oltp
  -> dbt_snapshot
  -> dbt_build
  -> dbt_test
  -> publish_metrics
```

Une tâche ne doit pas masquer un échec par un simple log. Le callback Slack d'échec indique au minimum environnement, `dag_id`, `task_id`, heure, tentative et lien vers les logs Airflow, sans exposer de secret ou de PII.

## 9. Sécurité, RGPD et sauvegardes

### Accès

- `engineer` : tous droits nécessaires sur OLTP et OLAP, sans superutilisateur ;
- `analyst` : `CONNECT` et `SELECT` sur OLAP uniquement, aucune création ni écriture ;
- ne pas créer l'utilisateur analyste dans le service OLTP, ou révoquer explicitement `CONNECT` si les deux bases partagent finalement un cluster ;
- créer un utilisateur nominatif par personne et attribuer le rôle collectif ;
- modifier les privilèges par défaut pour que les futures tables OLAP restent lisibles par `analyst`.

Les exports, logs et rejets peuvent contenir des données personnelles. Ils restent locaux, avec accès restreint, durée de conservation de 30 jours et aucune PII dans Slack. La procédure d'accès, rectification, suppression et maintenance est définie dans `docs/RGPD_MAINTENANCE.md`.

### Sauvegardes

- complète : `pg_dump` au format custom de toute la base OLAP ;
- partielle : `pg_dump` du schéma de snapshots ;
- fréquences différentes, noms horodatés et répertoire dédié ;
- mot de passe uniquement via `.pgpass` avec permissions `0600` ;
- rétention locale de 30 jours et purge automatique des dumps expirés ;
- restauration dans une base temporaire puis contrôles de schéma, cardinalités et requête de lecture.

## 10. Indicateurs de service proposés

- **SLI** : mesure observée, par exemple pourcentage de DAGs réussis sur 30 jours.
- **SLO** : objectif interne associé au SLI, par exemple 99 % de réussite.
- **SLA** : engagement de service formalisé, avec périmètre, fenêtre de mesure et réponse prévue en cas de non-respect.

| Indicateur | Calcul initial | Cible proposée |
|---|---|---|
| Taux de réussite | exécutions `ok` / exécutions terminées sur 30 jours | ≥ 99 % |
| Fraîcheur | maintenant − dernière `date_traitement` réussie | < 24 h après disponibilité du lot |
| Durée | heure de fin − heure de début du DAG | < 10 min pour les volumes fournis |
| Qualité | lignes rejetées / lignes traitées | < 1 %, et 100 % des rejets motivés |
| Réaction à une alerte | prise en charge − heure d'alerte | < 15 min en période de support |
| Sauvegardes | sauvegardes réussies / planifiées | 100 % |
| Restaurabilité | dernier test complet de restauration | réussi dans les 30 derniers jours |

Ces valeurs sont une baseline de démonstration et doivent être validées avec les responsables métier avant d'être qualifiées de SLA.

## 11. Registre de décisions (ADR)

Statuts : `Retenue`, `Proposée`, `Remplacée`.

| ID | Date | Décision | Justification | Statut |
|---|---|---|---|---|
| ADR-001 | 2026-11-30 | Utiliser Docker Compose et deux services PostgreSQL séparés | Reproductibilité et isolation OLTP/OLAP | Retenue |
| ADR-002 | 2026-11-30 | Réaliser l'ETL 1 en Python/pandas avec chargement transactionnel | Adapté aux volumes, lisible et conforme au brief | Retenue |
| ADR-003 | 2026-11-30 | Considérer chaque référentiel comme un état complet et les ventes comme insertion seule | Sémantique explicitement donnée par le brief | Retenue |
| ADR-004 | 2026-11-30 | Exclure `date_traitement` et `updated_at` des colonnes de comparaison dbt | Éviter les fausses versions techniques | Retenue |
| ADR-005 | 2026-11-30 | Générer des clés de substitution déterministes | Stabilité lors des rebuilds et tests reproductibles | Retenue |
| ADR-006 | 2026-11-30 | Écrire un fichier de rejets par fichier/lot/exécution | Diagnostic et traçabilité sans arrêter les lignes valides | Retenue |
| ADR-007 | 2026-11-30 | Utiliser une transaction par fichier | Éviter les états partiellement chargés | Retenue |
| ADR-008 | 2026-11-30 | Relier les faits aux versions courantes lors du build | Application littérale du brief | Retenue |
| ADR-009 | 2026-11-30 | Utiliser Metabase pour le dashboard SLA | Solution rapide connectée à PostgreSQL ; choix confirmé par le porteur du projet le 2026-12-02 | Retenue |
| ADR-010 | 2026-11-30 | Mesurer la cohérence monétaire avec `Decimal` et une tolérance de 0,01 | Éviter les erreurs binaires des flottants | Retenue |
| ADR-011 | 2026-11-30 | Figer PostgreSQL 16.6 et exposer OLTP/OLAP sur les ports locaux configurables 55432/55433 | Reproductibilité et réduction du risque de collision avec un PostgreSQL local | Retenue |
| ADR-012 | 2026-11-30 | Relier les deux PostgreSQL par `postgres_fdw` avec un compte OLTP en lecture seule | Permettre à dbt de snapshotter une source située sur un service distinct sans dupliquer l'ETL | Retenue |
| ADR-013 | 2026-11-30 | Figer dbt Core 1.9.1 et dbt-postgres 1.9.0 | Compatibilité validée avec Python 3.12 et PostgreSQL 16.6 | Retenue |
| ADR-014 | 2026-12-01 | Isoler Airflow 3.4.0 dans une image dédiée avec PostgreSQL, API server, scheduler et DAG processor | Éviter les conflits de dépendances avec l'image ETL et conserver un orchestrateur reproductible | Retenue |
| ADR-015 | 2026-12-01 | Exécuter les sauvegardes planifiées dans un conteneur dédié plutôt que dans le cron de l'hôte | Ne pas modifier la machine de travail et rendre la planification versionnable | Retenue |
| ADR-016 | 2026-12-01 | Publier des métriques non personnelles dans un schéma OLAP `ops` consommé en lecture seule par Metabase | Centraliser les SLI et appliquer le même modèle de droits que l'OLAP | Retenue |
| ADR-017 | 2026-12-01 | Effectuer la recette depuis zéro dans un projet Compose et des volumes dédiés | Prouver la reproductibilité sans détruire les données de travail | Retenue |
| ADR-018 | 2026-12-02 | Utiliser deux rôles collectifs et trois comptes nominatifs/techniques sans superutilisateur | Appliquer le moindre privilège et séparer clairement écriture, analyse et dashboard | Retenue |
| ADR-019 | 2026-12-02 | Tester Slack avec un DAG dédié sans écriture et sans retry | Prouver la livraison d'une alerte réelle sans altérer les données ni attendre cinq minutes | Retenue |
| ADR-020 | 2026-12-02 | Fixer à 30 jours la conservation locale des sauvegardes, rejets et événements ETL et fournir une purge explicite | Appliquer la limitation de conservation sans supprimer les sources ni masquer une purge destructive | Retenue |

## 12. Points à confirmer

| Sujet | Valeur provisoire | Décision attendue au plus tard |
|---|---|---|
| Utilisateurs nominatifs | `novashop_engineer_demo` et `novashop_analyst_demo`, secrets locaux dans `.env` | Décidé |
| Canal ou connexion Slack | `#novashop-alerts`, webhook local dans `.env` | Décidé |
| Fréquence réelle du DAG | Quotidienne à 06:00 Europe/Paris | Décidé et activé |
| Fenêtre de support du SLA | Heures ouvrées Europe/Paris | Avant qualification contractuelle |
| Fréquence/rétention des sauvegardes | Complète à 02:00, snapshots toutes les 6 h, rétention 30 jours | Décidé et activé |
| Outil de dashboard | Metabase confirmé le 2026-12-02 | Décidé |

## 13. Modèle d'ajout d'une décision

```text
ID : ADR-XXX
Date : AAAA-MM-JJ
Contexte :
Options étudiées :
Décision :
Conséquences positives :
Risques / compromis :
Statut : Proposée / Retenue / Remplacée par ADR-YYY
```
