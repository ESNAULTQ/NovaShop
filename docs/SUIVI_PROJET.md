# NovaShop — suivi d'avancement

## Mode d'emploi

Ce document est la source commune de vérité sur l'avancement. Il est mis à jour au minimum à la fin de chaque demi-journée et après tout test de recette.

Statuts autorisés : `À faire`, `En cours`, `Bloqué`, `En revue`, `Terminé`.

Pour chaque tâche terminée, renseigner une preuve : commande de test, lien de commit/PR, capture, fichier de log ou requête SQL. Un développement sans preuve reste `En revue`.

## Situation actuelle

| Champ | Valeur |
|---|---|
| Date de dernière mise à jour | 2026-12-02 |
| Phase | Jour 3 exécuté — gate finale validée |
| État global | Pipeline exploitable, sécurisé, sauvegardé et supervisé |
| Prochaine gate | Commit et push final par le porteur du projet |
| Blocage critique | Aucun identifié |

## Tableau de bord des livrables

| ID | Livrable | Responsable | Statut | Preuve / résultat | Prochaine action |
|---|---|---|---|---|---|
| CAD-01 | Lecture et synthèse du brief | — | Terminé | `Brief_NovaShop.pdf` analysé | Garder les critères de recette alignés |
| CAD-02 | Audit des lots 1 et 2 | — | Terminé | Inventaire dans `DECISIONS_TECHNIQUES.md` | Automatiser ces contrôles dans les tests |
| CAD-03 | Plan détaillé sur 3 jours | — | Terminé | `PLAN_3_JOURS.md` | Maintenir le suivi |
| INF-01 | Docker Compose et configuration | — | Terminé | Deux PostgreSQL 16.6 sains sur les ports 55432/55433 | Conserver les versions figées |
| INF-02 | DDL et migrations OLTP | — | Terminé | 4 tables, 4 PK, 3 FK et index ; DDL réappliqué avec succès | Étendre l'OLAP au Jour 2 |
| ETL-01 | Normalisation et validation CSV | — | Terminé | 6 tests unitaires verts ; lots 1 et 2 sans rejet | Maintenir les tests lors des évolutions |
| ETL-02 | Rejets et `etl_log.csv` | — | Terminé | Journal conforme, test de rejet vert, aucun rejet réel | Brancher Airflow au Jour 3 |
| ETL-03 | Upserts et idempotence OLTP | — | Terminé | Relances lots 1 et 2 : 0 insertion, 0 mise à jour | Intégrer les commandes au DAG |
| DBT-01 | Sources et snapshots | — | Terminé | Snapshots lot 1 `500/80`, puis lot 2 `595/95` ; relance `INSERT 0 0` | Orchestrer après chaque lot |
| DBT-02 | Dimensions et table de faits | — | Terminé | OLAP `595/95/9/655/5000`, 55 tests dbt verts | Intégrer au DAG et au dashboard |
| J3-PREP | Préparation opérationnelle du Jour 3 | Codex | Terminé | `JOUR_3_EXECUTION.md`, variables et arborescences préparées | Recueillir les trois confirmations puis exécuter J3.1 |
| ORC-01 | DAG Airflow | Codex | Terminé | DAG quotidien, import propre et exécution complète verte | Surveiller les exécutions planifiées |
| OBS-01 | Alerte Slack | Codex | Terminé | Livraison HTTP confirmée pour `novashop_alert_test.controlled_failure` | Conserver le DAG de test désactivé |
| SEC-01 | Rôles, utilisateurs et tests d'accès | Codex | Terminé | Matrice engineer/analyst/Metabase entièrement conforme | Rejouer après tout nouveau schéma |
| BAK-01 | Sauvegardes planifiées | Codex | Terminé | Dumps full/snapshots validés et cron conteneur actif | Contrôler `backup_log.csv` |
| BAK-02 | Test de restauration | Codex | Terminé | Full `9/595/95/5000`, snapshots `595/95` | Rejouer au moins mensuellement |
| SLA-01 | SLI/SLO/SLA et tableau de bord | Codex | Terminé | Dashboard Metabase avec 7 requêtes alimentées | Faire valider les SLO métier |
| DOC-01 | README et runbook | Codex | Terminé | README, runbook et décisions mis à jour | Maintenir avec les changements |
| REC-01 | Recette de bout en bout | Codex | Terminé | Projet `novashop_recipe` vierge, tests et idempotence verts | Réutiliser avant livraison |
| RGPD-01 | Conservation, droits des personnes et maintenance | Codex | Terminé | Procédure dédiée, audit/purge à 30 jours et calendrier de maintenance | Exécuter l'audit mensuel |

## Checklist des gates

### Fin du jour 1

- [x] Environnement reproductible depuis zéro.
- [x] Schéma OLTP créé avec contraintes et index.
- [x] Lot 1 chargé : 500 clients, 8 catégories, 80 produits, 0 vente.
- [x] Doublons, téléphone vide et codes postaux traités conformément au brief.
- [x] Rejets et journal testés.
- [x] Relance du lot 1 sans duplication.
- [x] Tests automatisés verts : 6 unitaires et 3 d'intégration.

### Fin du jour 2

- [x] Snapshots capturés après le lot 1 et après le lot 2.
- [x] Lot 2 chargé dans l'OLTP : 550 clients, 9 catégories, 85 produits, 5 000 ventes.
- [x] OLAP conforme : 595 clients, 95 produits, 9 catégories, 5 000 ventes.
- [x] 45 changements client et 10 changements produit historisés.
- [x] Une seule version courante par clé métier.
- [x] Aucune relation orpheline ni période SCD2 incohérente.
- [x] Relance du lot 2 et de dbt sans duplication.

### Fin du jour 3

- [x] DAG Airflow complet et planifié.
- [x] Erreur de test reçue sur Slack avec pipeline et étape.
- [x] Matrice de permissions conforme.
- [x] Sauvegardes complète et partielle planifiées.
- [x] Restaurations complète et partielle réussies.
- [x] Dashboard SLO alimenté et cibles visibles.
- [x] Recette de bout en bout réussie.
- [x] Procédure RGPD, rétention et plan de maintenance définis.
- [x] README, runbook et décisions à jour.

## Résultats de recette

Renseigner une ligne après chaque exécution significative.

| Date/heure | Environnement | Exécution | Résultat | Clients | Produits | Catégories | Ventes | Rejets | Durée ETL | Preuve |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 2026-11-30 16:26 CET | Local Docker | Lot 1 initial | Succès | 500 | 80 | 8 | 0 | 0 | 1,308 s | `logs/etl_log.csv`, tests d'intégration |
| 2026-11-30 16:27 CET | Local Docker | Lot 1 relancé | Succès, idempotent | 500 | 80 | 8 | 0 | 0 | 1,304 s | 588 lignes valides ignorées, aucun horodatage modifié |
| 2026-11-30 16:43 CET | Local Docker | Lot 2 initial | Succès | 550 | 85 | 9 | 5 000 | 0 | 2,688 s | OLAP 595/95/9/5 000, `dbt build` 66/66 |
| 2026-11-30 16:44 CET | Local Docker | Lot 2 relancé | Succès, idempotent | 550 | 85 | 9 | 5 000 | 0 | 2,589 s | 5 644 lignes valides ignorées, snapshot `INSERT 0 0` |
| 2026-12-01 10:04 CET | Local Docker | Recette complète Jour 2 | Succès, idempotent | 550 | 85 | 9 | 5 000 | 0 | 2,569 s | 66 ressources dbt et 13 tests Python validés |
| 2026-12-02 14:14 CET | Docker isolé | Recette complète Jour 3 | Succès, idempotent | 550 | 85 | 9 | 5 000 | 0 | < 2 min | 66 ressources dbt, 55 tests dbt et 7 tests d'intégration validés |

## Journal quotidien

| Date | Période | Réalisé | En cours / prochain | Blocage | Auteur |
|---|---|---|---|---|---|
| 2026-11-30 | Cadrage | Brief lu, deux lots audités, plan et documentation initialisés | Affecter les responsables et démarrer J1.1 | Aucun | — |
| 2026-11-30 | Jour 1 | Git consolidé, Docker/OLTP, ETL, rejets, logs, lot 1 et relance validés ; 9 tests verts | Initialiser dbt et capturer les snapshots du lot 1 | Aucun | Codex |
| 2026-11-30 | Jour 2 | FDW lecture seule, dbt, snapshots SCD2, OLAP, lot 2 et relance validés ; 55 tests dbt et 13 tests Python verts | Préparer Airflow, Slack, rôles, sauvegardes et SLA | Accès externes Slack/utilisateurs à fournir | Codex |
| 2026-12-01 | Revalidation Jour 2 | Sources compilables, configuration Compose valide et historique ETL contrôlé : 17 succès, 3 étapes ignorées attendues, 0 rejet | Rejouer la recette Docker dès que le démon est démarré | Docker arrêté ; démarrage avec authentification locale requis | Codex |
| 2026-12-01 | Recette Jour 2 | Lot 2, snapshots, build dbt, cardinalités et tests rejoués avec succès ; idempotence confirmée | Préparer le Jour 3 | Aucun | Codex |
| 2026-12-01 | Préparation Jour 3 | Runbook horaire, matrice de recette, variables sans secret et arborescences Airflow/sécurité/backup/dashboard préparés | Obtenir webhook Slack, comptes nominatifs et validation Metabase ; commencer J3.1 | Trois décisions externes attendues, non bloquantes pour le développement local | Codex |
| 2026-12-02 | Accès Jour 3 | Metabase confirmé, comptes PostgreSQL et webhook Slack configurés dans `.env`, isolation Git vérifiée | Démarrer l'implémentation J3.1 Airflow | Aucun | Codex |
| 2026-12-02 | Jour 3 | Airflow, Slack, rôles, backups/restaurations, métriques, Metabase et recette isolée validés | Faire valider les SLO avec le métier | Aucun blocage technique | Codex |
| 2026-12-02 | Préparation du rendu | Journal aligné sur les IDs Airflow, matrice de droits étendue, procédure RGPD et maintenance ajoutée | Commit et push par le porteur du projet | Aucun blocage technique | Codex |

## Blocages et risques actifs

| ID | Date | Description | Impact | Responsable | Action / échéance | Statut |
|---|---|---|---|---|---|---|
| R-01 | 2026-11-30 | Webhook/canal Slack non fourni | A empêché de préparer le test réel de l'alerte | Utilisateur | Webhook configuré localement pour `#novashop-alerts` le 2026-12-02 | Résolu |
| R-02 | 2026-11-30 | Noms des utilisateurs nominatifs non fournis | A différé la création finale des comptes | Utilisateur | Comptes `novashop_engineer_demo` et `novashop_analyst_demo` confirmés le 2026-12-02 | Résolu |
| R-03 | 2026-11-30 | Outil de dashboard non imposé | A retardé le choix du provisionnement | Utilisateur | Metabase confirmé le 2026-12-02 | Résolu |
| R-04 | 2026-12-01 | Démon Docker local arrêté | A temporairement empêché une nouvelle exécution de la recette | Utilisateur | Docker démarré et recette complète réussie à 10:04 CET | Résolu |

## Décisions et changements

Les détails et justifications sont conservés dans [DECISIONS_TECHNIQUES.md](DECISIONS_TECHNIQUES.md).

| Date | Référence | Résumé | Impact planning |
|---|---|---|---|
| 2026-11-30 | ADR-001 à ADR-010 | Baseline technique initiale définie | Permet de démarrer le jour 1 |
| 2026-11-30 | ADR-011 | PostgreSQL 16.6 et ports locaux configurables figés | Environnement du Jour 1 reproductible |
| 2026-11-30 | ADR-012 à ADR-013 | FDW lecture seule et versions dbt figées | OLTP/OLAP séparés tout en permettant les snapshots |
| 2026-12-01 | ADR-014 à ADR-017 | Architecture proposée pour Airflow, backups, métriques et recette isolée | Réduit les risques d'intégration et protège les données de travail |
| 2026-12-02 | ADR-009 | Metabase confirmé pour le dashboard SLA | Le provisionnement du dashboard peut commencer |
| 2026-12-02 | ADR-014 à ADR-020 | Architecture opérationnelle, moindre privilège et conservation RGPD validés | Jour 3 reproductible et exploitable |

## Compte rendu de fin de journée

À copier pour chaque journée :

```text
Date :
Gate visée :
Gate atteinte : oui / non
Terminé :
Tests et preuves :
Écarts par rapport au plan :
Décisions prises :
Blocages :
Priorité du lendemain :
```

