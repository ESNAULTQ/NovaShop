#!/usr/bin/env bash
set -euo pipefail

source /run/novashop-backup.env

kind="${1:-}"
case "$kind" in
    full)
        target_directory=/backups/full
        prefix=novashop_olap_full
        dump_options=()
        ;;
    snapshots)
        target_directory=/backups/snapshots
        prefix=novashop_olap_snapshots
        dump_options=(--schema=snapshots)
        ;;
    *)
        echo "usage: backup_runner.sh {full|snapshots}" >&2
        exit 2
        ;;
esac

started_epoch=$(date +%s)
timestamp=$(date -u +%Y%m%dT%H%M%SZ)
file_name="${prefix}_${timestamp}.dump"
final_path="${target_directory}/${file_name}"
temporary_path="${final_path}.tmp.$$"
checksum=unavailable
status=ERROR

write_log() {
    local ended_epoch duration size
    ended_epoch=$(date +%s)
    duration=$((ended_epoch - started_epoch))
    size=0
    if [[ -f "$final_path" ]]; then
        size=$(stat --format=%s "$final_path")
    fi
    (
        flock 9
        printf '%s,%s,%s,%s,%s,%s,%s\n' \
            "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$kind" "$file_name" \
            "$duration" "$size" "$status" "$checksum" >&9
    ) 9>>/logs/backup_log.csv
}

cleanup() {
    rm -f -- "$temporary_path"
}
trap cleanup EXIT

if pg_dump \
    --host "$OLAP_HOST" --port "$OLAP_PORT" \
    --username "$OLAP_USER" --dbname "$OLAP_DB" \
    --format=custom --compress=9 --no-owner --no-acl \
    "${dump_options[@]}" --file "$temporary_path" \
    && pg_restore --list "$temporary_path" >/dev/null; then
    mv -- "$temporary_path" "$final_path"
    checksum=$(sha256sum "$final_path" | awk '{print $1}')
    (
        cd "$target_directory"
        printf '%s  %s\n' "$checksum" "$file_name" > "${file_name}.sha256"
    )
    find "$target_directory" -type f -mtime "+${BACKUP_RETENTION_DAYS}" \
        \( -name '*.dump' -o -name '*.dump.sha256' \) -delete
    status=SUCCESS
    write_log
    printf 'backup_success type=%s file=%s sha256=%s\n' "$kind" "$file_name" "$checksum"
else
    write_log
    echo "backup_failed type=${kind}" >&2
    exit 1
fi
