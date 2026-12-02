# NovaShop — procédure RGPD et plan de maintenance

## 1. Périmètre et responsabilités

Les données client (identité, coordonnées, adresse et date de naissance) sont
traitées comme des données personnelles, y compris dans cet environnement de
démonstration. La finalité est limitée à la construction et à la validation de
la chaîne NovaShop. Elles ne doivent pas être réutilisées pour du marketing,
exportées vers un service tiers ou copiées dans Slack, Metabase, un ticket ou
un journal projet.

Le porteur du projet est responsable de la finalité et de la durée de
conservation. L'utilisateur engineer exécute les opérations autorisées ; les
comptes analyst et Metabase restent en lecture seule sur l'OLAP. Toute demande
d'accès, rectification ou suppression est enregistrée avec un identifiant de
demande et un `client_id`, jamais avec l'adresse, l'e-mail ou le nom complet.

## 2. Mesures appliquées

- minimisation : seuls les champs du brief sont chargés ; les métriques `ops`
  ne contiennent ni ligne source, ni nom, ni e-mail ;
- cloisonnement : l'analyste ne peut pas se connecter à l'OLTP et ne possède
  que `SELECT` sur les schémas OLAP autorisés ;
- confidentialité : `.env`, les rejets, journaux d'exécution et sauvegardes ne
  sont pas versionnés ; `.env`, `etl_log.csv` et les nouveaux rejets utilisent
  le mode `0600` ;
- traçabilité : les traitements, rejets, sauvegardes, restaurations et contrôles
  sont historisés sans secret ;
- limitation de conservation : les sauvegardes, rejets et événements ETL ont
  une durée locale de 30 jours par défaut.

Les lots sources restent disponibles pendant la recette et l'évaluation. À la
clôture du projet, ils sont supprimés des postes et archives de travail qui ne
sont plus nécessaires, selon les règles de l'organisme responsable du rendu.

## 3. Conservation et purge

| Support | Contenu | Durée locale | Mécanisme |
|---|---|---:|---|
| `rejets/` | ligne source invalide et motif | 30 jours | `make privacy-purge` |
| `logs/etl_log.csv` | métadonnées de traitement | 30 jours | filtrage par `date_traitement` |
| `backups/full` et `backups/snapshots` | copie OLAP | 30 jours | purge automatique du planificateur |
| `logs/project_history.csv` | jalons sans donnée personnelle | durée du projet | revue à la clôture |
| schémas `ops` | métriques techniques non personnelles | durée du projet | revue à la clôture |

La durée est configurée par `RGPD_RETENTION_DAYS` et
`BACKUP_RETENTION_DAYS`. L'audit est sans suppression :

```bash
make privacy-audit
```

La purge doit être lancée uniquement pendant une fenêtre sans chargement ETL,
après lecture du résultat de l'audit :

```bash
make privacy-purge
make privacy-audit
```

Le script refuse une racine qui n'est pas un projet NovaShop et ne supprime ni
les lots sources, ni une base PostgreSQL, ni une sauvegarde. La purge des
sauvegardes est exclusivement gérée par le conteneur dédié.

## 4. Accès, rectification et suppression

1. Vérifier l'identité et l'autorité du demandeur hors du dépôt technique.
2. Créer une référence de demande sans donnée personnelle et déterminer le
   `client_id` concerné.
3. Pour un accès, produire un export limité aux lignes de ce client dans
   l'OLTP et l'OLAP, le transmettre par le canal validé puis supprimer l'export.
4. Pour une rectification, corriger la source de référence, augmenter son
   `updated_at`, relancer ETL, snapshot et build dbt, puis contrôler la version
   courante.
5. Pour une suppression, faire valider l'impact sur les ventes et obligations
   de conservation, puis supprimer ou anonymiser dans une transaction contrôlée
   les faits et versions associés dans l'OLTP, les snapshots et l'OLAP.
6. Vérifier par requête que l'identifiant n'est plus présent et inscrire le
   résultat dans le journal projet sans donnée personnelle.

Les sauvegardes déjà créées ne sont pas modifiées sélectivement : leur accès
reste restreint, elles expirent au plus tard après 30 jours et toute restauration
doit réappliquer les suppressions intervenues depuis la date du dump avant une
remise en service.

## 5. Plan de maintenance

| Fréquence | Contrôle | Commande ou preuve |
|---|---|---|
| quotidienne | santé PostgreSQL, Airflow, backup et Metabase | `make status`, `make airflow-status`, `make metabase-status` |
| après chaque lot | tests, cardinalités, rejets et idempotence | `make test`, `make dbt-test`, `make counts`, `make olap-counts` |
| hebdomadaire | erreurs Airflow/Slack, espace disque, artefacts expirés | Airflow, `docker system df`, `make privacy-audit` |
| mensuelle | purge RGPD et restauration complète/partielle | `make privacy-purge`, `make restore-test` |
| trimestrielle | revue des comptes, droits, versions et secrets | `make security-test`, revue des dépendances et rotation locale |
| avant rendu | gate complète et recherche de secret | runbook, `git status`, `git diff --check` |

En cas d'incident, suspendre le DAG, conserver uniquement les preuves techniques
nécessaires, révoquer le secret compromis, corriger la cause, exécuter la gate
de recette puis documenter l'incident et sa clôture dans
`logs/project_history.csv`.
