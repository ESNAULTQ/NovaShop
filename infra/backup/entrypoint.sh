#!/usr/bin/env bash
set -euo pipefail

umask 077

required=(OLAP_HOST OLAP_PORT OLAP_DB OLAP_USER OLAP_PASSWORD BACKUP_RETENTION_DAYS)
for variable in "${required[@]}"; do
    if [[ -z "${!variable:-}" ]]; then
        echo "missing_environment_variable=${variable}" >&2
        exit 1
    fi
done

printf '%s:%s:*:%s:%s\n' \
    "$OLAP_HOST" "$OLAP_PORT" "$OLAP_USER" "$OLAP_PASSWORD" \
    > /run/novashop.pgpass
chmod 0600 /run/novashop.pgpass
export PGPASSFILE=/run/novashop.pgpass

{
    declare -p OLAP_HOST OLAP_PORT OLAP_DB OLAP_USER BACKUP_RETENTION_DAYS PGPASSFILE
    printf 'export OLAP_HOST OLAP_PORT OLAP_DB OLAP_USER BACKUP_RETENTION_DAYS PGPASSFILE\n'
} > /run/novashop-backup.env
chmod 0600 /run/novashop-backup.env

mkdir -p /backups/full /backups/snapshots /logs
if [[ ! -s /logs/backup_log.csv ]]; then
    printf 'event_at,event_type,file_name,duration_s,size_bytes,status,sha256\n' \
        > /logs/backup_log.csv
fi
chmod 0644 /logs/backup_log.csv

exec "$@"
