#!/usr/bin/env bash
set -euo pipefail

source /run/novashop-backup.env

full_target=novashop_restore_full_test
snapshots_target=novashop_restore_snapshots_test
allowed_targets=("$full_target" "$snapshots_target")
started_epoch=$(date +%s)

latest_dump() {
    local directory=$1
    find "$directory" -maxdepth 1 -type f -name '*.dump' -printf '%T@ %p\n' \
        | sort -nr | head -n 1 | cut -d' ' -f2-
}

assert_target() {
    local candidate=$1 allowed
    for allowed in "${allowed_targets[@]}"; do
        [[ "$candidate" == "$allowed" ]] && return 0
    done
    echo "unsafe_restore_target=${candidate}" >&2
    exit 2
}

drop_test_database() {
    local target=$1
    assert_target "$target"
    dropdb --host "$OLAP_HOST" --port "$OLAP_PORT" --username "$OLAP_USER" \
        --if-exists --force "$target"
}

create_test_database() {
    local target=$1
    assert_target "$target"
    createdb --host "$OLAP_HOST" --port "$OLAP_PORT" --username "$OLAP_USER" "$target"
}

log_restore() {
    local event_type=$1 file_name=$2 status=$3 checksum=$4
    local duration=$(( $(date +%s) - started_epoch ))
    (
        flock 9
        printf '%s,%s,%s,%s,0,%s,%s\n' \
            "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$event_type" "$file_name" \
            "$duration" "$status" "$checksum" >&9
    ) 9>>/logs/backup_log.csv
}

cleanup() {
    drop_test_database "$full_target" 2>/dev/null || true
    drop_test_database "$snapshots_target" 2>/dev/null || true
}
trap cleanup EXIT

full_dump=$(latest_dump /backups/full)
snapshots_dump=$(latest_dump /backups/snapshots)
if [[ -z "$full_dump" || -z "$snapshots_dump" ]]; then
    echo "restore_test_requires_full_and_snapshots_dumps" >&2
    exit 1
fi

for dump in "$full_dump" "$snapshots_dump"; do
    directory=$(dirname "$dump")
    base=$(basename "$dump")
    (cd "$directory" && sha256sum --check --status "${base}.sha256")
done

drop_test_database "$full_target"
create_test_database "$full_target"
pg_restore --host "$OLAP_HOST" --port "$OLAP_PORT" --username "$OLAP_USER" \
    --dbname "$full_target" --no-owner --no-acl --exit-on-error "$full_dump"

source_counts=$(psql --host "$OLAP_HOST" --port "$OLAP_PORT" --username "$OLAP_USER" \
    --dbname "$OLAP_DB" --tuples-only --no-align --command \
    "SELECT (SELECT count(*) FROM olap.dim_categorie)||','||(SELECT count(*) FROM olap.dim_client)||','||(SELECT count(*) FROM olap.dim_produit)||','||(SELECT count(*) FROM olap.fct_ventes);")
restored_counts=$(psql --host "$OLAP_HOST" --port "$OLAP_PORT" --username "$OLAP_USER" \
    --dbname "$full_target" --tuples-only --no-align --command \
    "SELECT (SELECT count(*) FROM olap.dim_categorie)||','||(SELECT count(*) FROM olap.dim_client)||','||(SELECT count(*) FROM olap.dim_produit)||','||(SELECT count(*) FROM olap.fct_ventes);")
[[ "$source_counts" == "$restored_counts" ]]
full_checksum=$(sha256sum "$full_dump" | awk '{print $1}')
log_restore restore_full "$(basename "$full_dump")" SUCCESS "$full_checksum"

drop_test_database "$snapshots_target"
create_test_database "$snapshots_target"
pg_restore --host "$OLAP_HOST" --port "$OLAP_PORT" --username "$OLAP_USER" \
    --dbname "$snapshots_target" --no-owner --no-acl --exit-on-error "$snapshots_dump"

source_snapshot_counts=$(psql --host "$OLAP_HOST" --port "$OLAP_PORT" --username "$OLAP_USER" \
    --dbname "$OLAP_DB" --tuples-only --no-align --command \
    "SELECT (SELECT count(*) FROM snapshots.snap_clients)||','||(SELECT count(*) FROM snapshots.snap_produits);")
restored_snapshot_counts=$(psql --host "$OLAP_HOST" --port "$OLAP_PORT" --username "$OLAP_USER" \
    --dbname "$snapshots_target" --tuples-only --no-align --command \
    "SELECT (SELECT count(*) FROM snapshots.snap_clients)||','||(SELECT count(*) FROM snapshots.snap_produits);")
[[ "$source_snapshot_counts" == "$restored_snapshot_counts" ]]
snapshots_checksum=$(sha256sum "$snapshots_dump" | awk '{print $1}')
log_restore restore_snapshots "$(basename "$snapshots_dump")" SUCCESS "$snapshots_checksum"

printf 'restore_success full_counts=%s snapshot_counts=%s\n' \
    "$restored_counts" "$restored_snapshot_counts"
