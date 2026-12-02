# Sauvegardes NovaShop

Le conteneur `backup-scheduler` exécute une sauvegarde OLAP complète chaque jour
à 02:00 et une sauvegarde du schéma `snapshots` toutes les six heures. Chaque
dump custom est validé, accompagné d'une empreinte SHA-256 et conservé 30 jours
par défaut.

`make backup-full`, `make backup-snapshots` et `make restore-test` permettent de
produire et restaurer immédiatement les deux formats. La restauration n'accepte
que les bases temporaires `novashop_restore_full_test` et
`novashop_restore_snapshots_test`, supprimées automatiquement après le test.

Les dumps sont générés sous `backups/`, répertoire ignoré par Git. Aucun mot de
passe n'est passé sur la ligne de commande ou écrit dans les journaux.
