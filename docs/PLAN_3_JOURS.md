# NovaShop — plan d'exécution sur 3 jours

## 1. Objectif à l'issue des trois jours

Livrer une chaîne de données démontrable et rejouable qui :

1. charge les lots CSV dans une base PostgreSQL OLTP en appliquant les règles de qualité ;
2. historise les clients et produits avec des snapshots dbt ;
3. construit l'entrepôt PostgreSQL OLAP en flocon ;
4. orchestre le traitement avec Airflow, journalise chaque fichier et alerte sur Slack en cas d'erreur ;
5. applique les droits, sauvegardes, contrôles de restauration et indicateurs de service demandés.

Le scénario de recette exécute obligatoirement le lot 1 avant le lot 2. Une relance du même lot ne doit ni dupliquer les données ni créer de fausses versions historiques.

## 2. Cibles de recette

| Contrôle | Après le lot 1 | Après le lot 2 |
|---|---:|---:|
| `olap.dim_client` | 500 versions | 595 versions |
| `olap.dim_produit` | 80 versions | 95 versions |
| `olap.dim_categorie` | 8 lignes | 9 lignes |
| `olap.fct_ventes` | 0 ligne | 5 000 lignes |

À ces cardinalités s'ajoutent les contrôles suivants :

- aucune clé étrangère orpheline dans l'OLTP ou l'OLAP ;
- les 45 changements métier de clients et les 10 recatégorisations de produits sont historisés ;
- la relance du lot 2 conserve 5 000 ventes et ne crée aucune version SCD2 supplémentaire ;
- chaque fichier traité possède une entrée complète dans `etl_log.csv` ;
- chaque rejet éventuel contient la ligne source, le fichier et un motif exploitable ;
- l'utilisateur analyste lit l'OLAP, ne peut pas y écrire et ne peut pas se connecter à l'OLTP ;
- une sauvegarde OLAP complète et une sauvegarde du schéma des snapshots sont restaurées avec succès.

## 3. Architecture de travail

```text
lot1 / lot2 (CSV immuables)
          |
          v
ETL 1 Python : lecture -> normalisation -> validation -> rejets -> upsert
          |                                      |
          v                                      v
PostgreSQL OLTP                            fichiers de rejets
          |
          v
dbt : snapshots -> staging -> dimensions / fait -> tests
          |
          v
PostgreSQL OLAP -> indicateurs SLA / tableau de bord

Airflow orchestre les étapes, etl_log.csv trace chaque fichier,
Slack reçoit les erreurs, cron lance les sauvegardes pg_dump.
```

La description détaillée des tables et choix techniques se trouve dans [DECISIONS_TECHNIQUES.md](DECISIONS_TECHNIQUES.md).

## 4. Guideline de réalisation

### Règles non négociables

1. **Ne jamais modifier les CSV sources.** Les corrections ont lieu en mémoire ou dans une zone de staging.
2. **Traiter un lot comme un état complet.** Clients, catégories et produits sont dédupliqués puis upsertés ; les ventes sont insérées uniquement si leur `vente_id` n'existe pas.
3. **Préserver les valeurs source utiles.** `updated_at` vient du fichier ; `date_traitement` est l'horodatage réel du chargement.
4. **Garantir l'idempotence.** Chaque étape doit supporter une relance après succès ou après échec partiel.
5. **Valider avant d'écrire.** Les lignes invalides vont dans un fichier de rejets avec motif et ne bloquent pas le reste du fichier.
6. **Écrire de façon atomique.** Un fichier est chargé dans une transaction ; un échec SQL provoque son rollback et un log `error`.
7. **Séparer configuration et secrets.** Aucun mot de passe ni webhook Slack dans Git ; utiliser variables d'environnement, connexions Airflow et `.pgpass`.
8. **Tester au niveau de chaque frontière.** CSV normalisé, contraintes OLTP, snapshots, modèles dbt, permissions et restauration.
9. **Tracer les écarts immédiatement.** Mettre à jour [SUIVI_PROJET.md](SUIVI_PROJET.md) et le registre de décisions dès qu'un choix ou blocage apparaît.
10. **Ne passer à la journée suivante qu'après le gate.** Une anomalie de cardinalité ou d'idempotence est bloquante.

### Convention de livraison

- une branche ou une petite série de commits par lot fonctionnel : infrastructure, ETL 1, dbt/OLAP, orchestration, exploitation ;
- un commit ne contient ni données générées, ni secrets, ni sauvegardes ;
- chaque merge nécessite au minimum un test automatisé pertinent et la mise à jour de la documentation associée ;
- les commandes de démonstration sont regroupées dans un `README.md` ou un `Makefile` afin que la recette soit reproductible.

### Répartition conseillée

Si plusieurs personnes travaillent en parallèle :

- flux A : Docker/PostgreSQL, schémas, rôles et sauvegardes ;
- flux B : ETL 1, qualité, rejets et journalisation ;
- flux C : dbt, snapshots, modèle OLAP et tests ;
- flux D : Airflow, Slack, SLA, tableau de bord et documentation.

Chaque flux désigne un responsable dans le tableau de suivi. Les interfaces communes — noms des tables, colonnes de log, chemins et variables d'environnement — sont figées le matin du jour 1.

## 5. Jour 1 — socle, modèle OLTP et lot 1

### Matin — cadrage exécutable

| Bloc | Travail | Preuve attendue |
|---|---|---|
| J1.1 | Créer l'arborescence, `.env.example`, `.gitignore`, configuration et commandes communes | Le dépôt démarre sans secret avec une commande documentée |
| J1.2 | Monter les PostgreSQL OLTP et OLAP, ajouter les healthchecks | Les deux bases répondent et leurs données persistent |
| J1.3 | Écrire les DDL OLTP, contraintes, index et migrations reproductibles | Les quatre tables sont recréables depuis zéro |
| J1.4 | Définir le contrat ETL : entrées, rejets, log, transactions, codes de sortie | Un exemple de log et un exemple de rejet sont validés |
| J1.5 | Préparer les tests unitaires des normalisations et validations | Les cas limites du brief sont couverts |

### Après-midi — ETL 1 et chargement du lot 1

| Bloc | Travail | Preuve attendue |
|---|---|---|
| J1.6 | Implémenter le lecteur CSV en texte, dont le code postal | `06000` reste une chaîne de cinq caractères |
| J1.7 | Normaliser clients, catégories et produits ; dédupliquer sur ID avec le `updated_at` le plus récent | Les doublons exacts n'arrêtent pas le chargement |
| J1.8 | Valider les types, e-mails, prix, clés étrangères et écrire les rejets | Une ligne artificiellement invalide produit un rejet explicite |
| J1.9 | Implémenter les upserts OLTP et `date_traitement` | Le lot 1 produit 500 clients, 8 catégories, 80 produits, 0 vente |
| J1.10 | Ajouter `etl_log.csv` et les tests d'intégration | Une ligne de log existe par fichier et contient les métriques attendues |
| J1.11 | Rejouer le lot 1 | Les cardinalités restent identiques |

### Gate de fin de jour 1

- démarrage depuis un environnement vide documenté ;
- lot 1 entièrement chargé, contrôlé et rejouable ;
- tests unitaires et d'intégration verts ;
- aucun secret ou artefact généré suivi par Git ;
- écarts et décisions consignés.

## 6. Jour 2 — historisation dbt, OLAP et lot 2

### Matin — snapshots et dimensions

| Bloc | Travail | Preuve attendue |
|---|---|---|
| J2.1 | Initialiser dbt et les sources OLTP | `dbt debug` et les tests de sources réussissent |
| J2.2 | Créer `snap_clients` et `snap_produits` en stratégie `check` | `date_traitement` et `updated_at` seuls ne créent pas de version métier |
| J2.3 | Construire `dim_client`, `dim_produit`, `dim_categorie`, `dim_date` | Clés de substitution uniques, périodes cohérentes, dimensions testées |
| J2.4 | Construire `fct_ventes` en incrémental | Unicité de `vente_id` et relations vers toutes les dimensions |
| J2.5 | Ajouter tests dbt `unique`, `not_null`, `relationships`, `accepted_values` et tests métier | `dbt build` est vert après le lot 1 |

### Après-midi — chargement et recette du lot 2

| Bloc | Travail | Preuve attendue |
|---|---|---|
| J2.6 | Charger le lot 2 dans l'ordre catégories → clients → produits → ventes | 9 catégories, 550 clients, 85 produits, 5 000 ventes dans l'OLTP |
| J2.7 | Exécuter snapshots et modèles OLAP | 595 / 95 / 9 / 5 000 dans les tables cibles |
| J2.8 | Vérifier l'historique SCD2 | 45 anciennes versions client et 10 anciennes versions produit sont fermées |
| J2.9 | Vérifier les montants et relations de faits | Aucun écart supérieur à 0,01 et aucune clé orpheline |
| J2.10 | Rejouer le lot 2 et `dbt build` | Aucune vente ou version supplémentaire |

### Gate de fin de jour 2

- les quatre cardinalités de recette correspondent au brief ;
- les périodes SCD2 ne se chevauchent pas et une seule version courante existe par clé métier ;
- le lot 2 et dbt sont idempotents ;
- tous les tests dbt et les requêtes de contrôle sont verts ;
- les résultats et preuves sont reportés dans le suivi.

## 7. Jour 3 — orchestration, sécurité, exploitation et démonstration

### Matin — automatisation et sécurité

| Bloc | Travail | Preuve attendue |
|---|---|---|
| J3.1 | Créer le DAG Airflow avec étapes courtes et dépendances explicites | La vue Graph montre l'ordre ETL 1 → snapshots → modèles → contrôles |
| J3.2 | Brancher journalisation, retry raisonnable et callback Slack | Une erreur contrôlée nomme le `dag_id` et le `task_id` dans Slack |
| J3.3 | Créer rôles et utilisateurs nominatifs engineer/analyst | Matrice de tests de permissions entièrement conforme |
| J3.4 | Configurer `.pgpass`, sauvegarde complète et sauvegarde du schéma snapshot | Deux fichiers horodatés sont produits sans mot de passe visible |
| J3.5 | Planifier les deux sauvegardes à des fréquences différentes | Entrées cron documentées et vérifiables |

### Après-midi — observabilité et recette finale

| Bloc | Travail | Preuve attendue |
|---|---|---|
| J3.6 | Définir SLI, SLO et engagement SLA ; calculer les indicateurs depuis les logs et bases | Les formules et cibles sont documentées |
| J3.7 | Construire le tableau de bord minimal | Fraîcheur, réussite, durée, qualité, alertes et sauvegardes sont visibles |
| J3.8 | Restaurer les sauvegardes dans des bases temporaires et comparer les cardinalités | Procès-verbal de restauration réussi |
| J3.9 | Exécuter la recette complète depuis zéro, lot 1 puis lot 2, puis relance | Toutes les preuves des gates sont capturées |
| J3.10 | Finaliser README, runbook, diagrammes et journal de décisions | Une autre personne peut exécuter et diagnostiquer la chaîne |
| J3.11 | Répéter la démonstration et corriger les écarts bloquants | Démonstration chronométrée et sans manipulation cachée |

### Gate final

- recette fonctionnelle et idempotente de bout en bout ;
- alertes, permissions, sauvegardes et restauration réellement testées ;
- dashboard alimenté par des données mesurées ;
- documentation d'installation, d'exploitation et de dépannage à jour ;
- aucune décision importante non consignée et aucun blocage critique ouvert.

## 8. Ordre de démonstration conseillé

1. démarrer les services et montrer leur santé ;
2. lancer le lot 1, lire le journal et contrôler les cardinalités ;
3. lancer dbt puis le lot 2 et montrer les versions SCD2 ;
4. relancer le lot 2 pour prouver l'idempotence ;
5. provoquer une erreur sans données sensibles et montrer l'alerte Slack ;
6. tester les droits analyste/engineer ;
7. afficher le tableau de bord SLA ;
8. restaurer une sauvegarde et comparer les comptes.

## 9. Risques à surveiller dès le début

| Risque | Effet | Réponse prévue |
|---|---|---|
| Snapshot exécuté trop tard | Perte de l'état du lot 1 | Exécuter les snapshots après chaque lot et avant le lot suivant |
| `date_traitement` inclus dans le `check` dbt | Nouvelle version à chaque relance | Exclure les colonnes techniques du `check_cols` |
| Code postal inféré comme entier | Perte du zéro initial | Forcer le type texte dès la lecture |
| Fait chargé avant les dimensions | Clés de substitution introuvables | Dépendances Airflow/dbt strictes et tests de relations |
| Échec au milieu d'un fichier | Chargement partiel | Transaction par fichier et rollback |
| Relance d'une vente | Doublon dans le fait | PK `vente_id`, `ON CONFLICT DO NOTHING`, modèle incrémental unique |
| Temps insuffisant au jour 3 | Exploitation non testée | Préparer rôles, sauvegardes et métriques dès le jour 1 |

