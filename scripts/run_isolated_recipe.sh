#!/usr/bin/env bash
set -euo pipefail

export COMPOSE_PROJECT_NAME=novashop_recipe
export OLTP_PORT=56432
export OLAP_PORT=56433

if [[ "$COMPOSE_PROJECT_NAME" != "novashop_recipe" ]]; then
    echo "unsafe_compose_project_name" >&2
    exit 2
fi

cleanup() {
    docker compose --project-name novashop_recipe down --volumes --remove-orphans
}
trap cleanup EXIT

# Garantit un environnement réellement vierge, sans toucher au projet novashop.
cleanup
docker compose --project-name novashop_recipe up -d --wait postgres-oltp postgres-olap

docker compose --project-name novashop_recipe run --rm etl python -m etl.cli --lot lot1
lot1_counts=$(docker compose --project-name novashop_recipe exec -T postgres-oltp \
    sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT (SELECT count(*) FROM oltp.categories)||'"'"','"'"'||(SELECT count(*) FROM oltp.clients)||'"'"','"'"'||(SELECT count(*) FROM oltp.produits)||'"'"','"'"'||(SELECT count(*) FROM oltp.ventes);"')
[[ "$lot1_counts" == "8,500,80,0" ]]

docker compose --project-name novashop_recipe run --rm dbt python -m etl.fdw_setup
docker compose --project-name novashop_recipe run --rm dbt dbt snapshot
docker compose --project-name novashop_recipe run --rm dbt dbt build

docker compose --project-name novashop_recipe run --rm etl python -m etl.cli --lot lot2
docker compose --project-name novashop_recipe run --rm dbt dbt snapshot
docker compose --project-name novashop_recipe run --rm dbt dbt build
docker compose --project-name novashop_recipe run --rm dbt dbt test
docker compose --project-name novashop_recipe run --rm etl pytest -m integration tests/integration

oltp_counts=$(docker compose --project-name novashop_recipe exec -T postgres-oltp \
    sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT (SELECT count(*) FROM oltp.categories)||'"'"','"'"'||(SELECT count(*) FROM oltp.clients)||'"'"','"'"'||(SELECT count(*) FROM oltp.produits)||'"'"','"'"'||(SELECT count(*) FROM oltp.ventes);"')
olap_counts=$(docker compose --project-name novashop_recipe exec -T postgres-olap \
    sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT (SELECT count(*) FROM olap.dim_categorie)||'"'"','"'"'||(SELECT count(*) FROM olap.dim_client)||'"'"','"'"'||(SELECT count(*) FROM olap.dim_produit)||'"'"','"'"'||(SELECT count(*) FROM olap.dim_date)||'"'"','"'"'||(SELECT count(*) FROM olap.fct_ventes);"')
[[ "$oltp_counts" == "9,550,85,5000" ]]
[[ "$olap_counts" == "9,595,95,655,5000" ]]

docker compose --project-name novashop_recipe run --rm etl python -m etl.cli --lot lot2
docker compose --project-name novashop_recipe run --rm dbt dbt snapshot
docker compose --project-name novashop_recipe run --rm dbt dbt build

oltp_counts_after=$(docker compose --project-name novashop_recipe exec -T postgres-oltp \
    sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT (SELECT count(*) FROM oltp.categories)||'"'"','"'"'||(SELECT count(*) FROM oltp.clients)||'"'"','"'"'||(SELECT count(*) FROM oltp.produits)||'"'"','"'"'||(SELECT count(*) FROM oltp.ventes);"')
olap_counts_after=$(docker compose --project-name novashop_recipe exec -T postgres-olap \
    sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT (SELECT count(*) FROM olap.dim_categorie)||'"'"','"'"'||(SELECT count(*) FROM olap.dim_client)||'"'"','"'"'||(SELECT count(*) FROM olap.dim_produit)||'"'"','"'"'||(SELECT count(*) FROM olap.dim_date)||'"'"','"'"'||(SELECT count(*) FROM olap.fct_ventes);"')
[[ "$oltp_counts_after" == "$oltp_counts" ]]
[[ "$olap_counts_after" == "$olap_counts" ]]

printf 'isolated_recipe_success lot1=%s oltp=%s olap=%s idempotent=true\n' \
    "$lot1_counts" "$oltp_counts" "$olap_counts"
