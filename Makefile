ifneq (,$(wildcard ./.env))
include .env
export
endif

.PHONY: help build up down status migrate setup-fdw test test-unit test-integration load-lot1 load-lot2 counts logs dbt-debug dbt-snapshot dbt-build dbt-test olap-counts day3-secrets build-airflow airflow-init airflow-up airflow-status airflow-dags airflow-test metrics-publish security-apply security-test build-backup backup-up backup-full backup-snapshots restore-test metabase-up metabase-provision metabase-status privacy-audit privacy-purge recipe-day3

help:
	@echo "NovaShop — commandes disponibles"
	@echo "  make build             Construire l'image ETL"
	@echo "  make up                Démarrer les deux PostgreSQL"
	@echo "  make status            Afficher l'état des services"
	@echo "  make migrate           Réappliquer le DDL OLTP"
	@echo "  make test-unit         Lancer les tests sans base"
	@echo "  make load-lot1         Charger le lot 1"
	@echo "  make setup-fdw         Exposer l'OLTP en lecture seule dans l'OLAP"
	@echo "  make dbt-snapshot      Capturer les versions clients et produits"
	@echo "  make dbt-build         Construire et tester les modèles OLAP"
	@echo "  make load-lot2         Charger le lot 2"
	@echo "  make olap-counts       Afficher les cardinalités OLAP"
	@echo "  make test-integration  Contrôler le lot 1 en base"
	@echo "  make counts            Afficher les cardinalités OLTP"
	@echo "  make logs              Afficher le journal ETL"
	@echo "  make down              Arrêter les services sans supprimer les données"
	@echo "  make day3-secrets      Générer localement les secrets techniques manquants"
	@echo "  make build-airflow     Construire l'image Airflow 3.4.0"
	@echo "  make airflow-init      Initialiser la base de métadonnées Airflow"
	@echo "  make airflow-up        Démarrer l'API, le scheduler et le processeur de DAG"
	@echo "  make airflow-dags      Vérifier la liste et les erreurs d'import des DAG"
	@echo "  make airflow-test      Tester le DAG NovaShop sans planification"
	@echo "  make metrics-publish   Publier les métriques ETL dans l'OLAP"
	@echo "  make security-apply    Créer les comptes et appliquer les permissions"
	@echo "  make security-test     Tester la matrice de permissions par connexion"
	@echo "  make backup-up         Démarrer la planification des sauvegardes"
	@echo "  make backup-full       Produire une sauvegarde OLAP complète"
	@echo "  make backup-snapshots  Sauvegarder le schéma snapshots"
	@echo "  make restore-test      Restaurer et contrôler les deux sauvegardes"
	@echo "  make metabase-up       Démarrer Metabase et sa base applicative"
	@echo "  make metabase-provision Créer la source OLAP et le dashboard"
	@echo "  make privacy-audit      Lister les artefacts expirés sans les supprimer"
	@echo "  make privacy-purge      Purger les rejets et lignes ETL expirés"
	@echo "  make recipe-day3       Rejouer la recette dans un projet isolé"

build:
	COMPOSE_BAKE=false docker compose build etl

up:
	docker compose up -d postgres-oltp postgres-olap

down:
	docker compose down

status:
	docker compose ps

migrate:
	docker compose exec -T postgres-oltp psql -v ON_ERROR_STOP=1 -U $(OLTP_USER) -d $(OLTP_DB) -f /docker-entrypoint-initdb.d/01_schema.sql

setup-fdw:
	docker compose run --rm dbt python -m etl.fdw_setup

test: test-unit test-integration

test-unit:
	docker compose run --rm --no-deps etl pytest -m "not integration" tests/unit

test-integration:
	docker compose run --rm etl pytest -m integration tests/integration

load-lot1:
	docker compose run --rm etl python -m etl.cli --lot lot1

load-lot2:
	docker compose run --rm etl python -m etl.cli --lot lot2

dbt-debug:
	docker compose run --rm dbt dbt debug

dbt-snapshot:
	docker compose run --rm dbt dbt snapshot

dbt-build:
	docker compose run --rm dbt dbt build

dbt-test:
	docker compose run --rm dbt dbt test

counts:
	docker compose exec -T postgres-oltp psql -U $(OLTP_USER) -d $(OLTP_DB) -c "SELECT 'categories' AS table_name, count(*) FROM oltp.categories UNION ALL SELECT 'clients', count(*) FROM oltp.clients UNION ALL SELECT 'produits', count(*) FROM oltp.produits UNION ALL SELECT 'ventes', count(*) FROM oltp.ventes ORDER BY table_name;"

logs:
	@sed -n '1,200p' logs/etl_log.csv

olap-counts:
	docker compose exec -T postgres-olap psql -U $(OLAP_USER) -d $(OLAP_DB) -c "SELECT 'dim_categorie' AS table_name, count(*) FROM olap.dim_categorie UNION ALL SELECT 'dim_client', count(*) FROM olap.dim_client UNION ALL SELECT 'dim_date', count(*) FROM olap.dim_date UNION ALL SELECT 'dim_produit', count(*) FROM olap.dim_produit UNION ALL SELECT 'fct_ventes', count(*) FROM olap.fct_ventes ORDER BY table_name;"

day3-secrets:
	python3 scripts/configure_day3_secrets.py

build-airflow:
	COMPOSE_BAKE=false docker compose --profile orchestration build airflow-init

airflow-init:
	docker compose --profile orchestration up airflow-init

airflow-up:
	docker compose --profile orchestration up -d airflow-apiserver airflow-scheduler airflow-dag-processor

airflow-status:
	docker compose --profile orchestration ps

airflow-dags:
	docker compose run --rm airflow-cli dags list
	docker compose run --rm airflow-cli dags list-import-errors

airflow-test:
	docker compose run --rm airflow-cli dags test novashop_pipeline 2026-12-02

metrics-publish:
	docker compose run --rm etl python -m etl.metrics

security-apply:
	docker compose run --rm -e SECURITY_MODE=apply etl python -m etl.security

security-test:
	docker compose run --rm -e SECURITY_MODE=test etl python -m etl.security

build-backup:
	COMPOSE_BAKE=false docker compose --profile operations build backup-scheduler

backup-up:
	docker compose --profile operations up -d backup-scheduler

backup-full:
	docker compose run --rm backup-scheduler /usr/local/bin/backup_runner.sh full

backup-snapshots:
	docker compose run --rm backup-scheduler /usr/local/bin/backup_runner.sh snapshots

restore-test:
	docker compose run --rm backup-scheduler /usr/local/bin/restore_test.sh

metabase-up:
	docker compose --profile dashboard up -d metabase

metabase-provision:
	METABASE_URL=http://localhost:$${METABASE_PORT:-3000} python3 scripts/provision_metabase.py

metabase-status:
	docker compose --profile dashboard ps metabase metabase-db

privacy-audit:
	python3 scripts/purge_sensitive_artifacts.py --retention-days $${RGPD_RETENTION_DAYS:-30}

privacy-purge:
	python3 scripts/purge_sensitive_artifacts.py --apply --retention-days $${RGPD_RETENTION_DAYS:-30}

recipe-day3:
	bash scripts/run_isolated_recipe.sh

