# NovaShop — configuration des accès du Jour 3

## 1. Ce qui doit être fourni

Seuls trois choix sont attendus du porteur du projet :

1. le nom du compte PostgreSQL engineer ;
2. le nom du compte PostgreSQL analyst ;
3. un webhook Slack, enregistré localement dans `.env` et jamais communiqué dans une conversation.

Les comptes Airflow, Metabase et les comptes de service techniques seront créés localement pendant l'implémentation. Aucun compte GitHub, Docker Hub ou système d'exploitation n'est demandé.

## 2. Identifiants PostgreSQL

Ces identifiants n'existent pas encore : il n'y a rien à rechercher sur une plateforme. Ils seront créés dans les conteneurs PostgreSQL NovaShop.

Pour une démonstration locale, les valeurs recommandées sont :

```text
ENGINEER_USERNAME=novashop_engineer_demo
ANALYST_USERNAME=novashop_analyst_demo
```

Dans un contexte réel, utiliser un identifiant nominatif stable, en minuscules, sans espace ni accent, par exemple `alice_durand_engineer`. Ne jamais réutiliser un mot de passe personnel ou d'entreprise.

Générer séparément les deux mots de passe dans le terminal :

```bash
openssl rand -hex 24
openssl rand -hex 24
```

Chaque commande produit un mot de passe différent. Les copier uniquement dans `.env` :

```dotenv
ENGINEER_USERNAME=novashop_engineer_demo
ENGINEER_PASSWORD=remplacer_par_le_premier_mot_de_passe
ANALYST_USERNAME=novashop_analyst_demo
ANALYST_PASSWORD=remplacer_par_le_second_mot_de_passe
```

## 3. Webhook Slack

Procédure officielle : <https://api.slack.com/messaging/webhooks>

1. disposer d'un workspace Slack sur lequel l'installation d'une application est autorisée ;
2. créer de préférence un canal de test `#novashop-alerts` ;
3. ouvrir <https://api.slack.com/apps> et sélectionner **Create New App**, puis **From scratch** ;
4. nommer l'application `NovaShop Alerts` et choisir le workspace ;
5. dans **Incoming Webhooks**, activer **Activate Incoming Webhooks** ;
6. cliquer sur **Add New Webhook to Workspace** ;
7. sélectionner `#novashop-alerts`, puis autoriser l'application ;
8. copier l'URL générée, qui commence normalement par `https://hooks.slack.com/services/` ;
9. inscrire cette URL uniquement dans `.env` :

```dotenv
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/VALEUR_SECRETE
```

Si l'installation est interdite, demander à l'administrateur du workspace d'autoriser l'application ou de créer le webhook pour ce canal.

Le webhook est un secret. Ne jamais le coller dans une conversation, un commit, une capture d'écran, un ticket ou un document. Slack peut révoquer les webhooks exposés publiquement.

## 4. Contrôles locaux

Vérifier que `.env` est ignoré par Git :

```bash
git check-ignore -v .env
```

La sortie doit mentionner la règle `.env` du fichier `.gitignore`.

Ne pas tester le webhook manuellement avec une commande qui resterait dans l'historique du terminal. Le test sera réalisé par le callback Airflow, sans afficher l'URL.

## 5. Réponse attendue

Une fois terminé, communiquer uniquement :

```text
Comptes PostgreSQL choisis : novashop_engineer_demo / novashop_analyst_demo
Variables enregistrées dans .env : oui
Webhook Slack enregistré dans .env : oui
Canal de test : #novashop-alerts
```

Ne communiquer ni les deux mots de passe ni l'URL du webhook.
