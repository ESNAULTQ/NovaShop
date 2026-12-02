from __future__ import annotations

import csv
from datetime import datetime
import hashlib
import os
from pathlib import Path

import psycopg


EVENT_COLUMNS = {
    "date_traitement",
    "pipeline",
    "etape",
    "fichier_entree",
    "duree_s",
    "lignes_traitees",
    "lignes_rejetees",
    "statut",
}

BACKUP_EVENT_COLUMNS = {
    "event_at",
    "event_type",
    "file_name",
    "duration_s",
    "size_bytes",
    "status",
    "sha256",
}


def read_metric_events(path: Path) -> list[dict[str, object]]:
    if not path.exists():
        return []
    events: list[dict[str, object]] = []
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = EVENT_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"missing_metric_columns={sorted(missing)}")
        for row in reader:
            identity = "|".join(str(row[column]) for column in sorted(EVENT_COLUMNS))
            source = row["fichier_entree"]
            lot = source.split("/", 1)[0] if "/" in source else "unknown"
            events.append(
                {
                    "event_id": hashlib.sha256(identity.encode("utf-8")).hexdigest(),
                    "event_at": datetime.fromisoformat(row["date_traitement"]),
                    "pipeline": row["pipeline"],
                    "step": row["etape"],
                    "lot": lot,
                    "duration_s": float(row["duree_s"]),
                    "processed_rows": int(row["lignes_traitees"]),
                    "rejected_rows": int(row["lignes_rejetees"]),
                    "status": row["statut"],
                }
            )
    return events


def read_backup_events(path: Path) -> list[dict[str, object]]:
    if not path.exists():
        return []
    events: list[dict[str, object]] = []
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = BACKUP_EVENT_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"missing_backup_metric_columns={sorted(missing)}")
        for row in reader:
            identity = "|".join(str(row[column]) for column in sorted(BACKUP_EVENT_COLUMNS))
            events.append(
                {
                    "event_id": hashlib.sha256(identity.encode("utf-8")).hexdigest(),
                    "event_at": datetime.fromisoformat(row["event_at"]),
                    "event_type": row["event_type"],
                    "file_name": Path(row["file_name"]).name,
                    "duration_s": float(row["duration_s"]),
                    "size_bytes": int(row["size_bytes"]),
                    "status": row["status"],
                    "sha256": row["sha256"],
                }
            )
    return events


def _connection_kwargs() -> dict[str, object]:
    return {
        "host": os.getenv("OLAP_HOST", "localhost"),
        "port": int(os.getenv("OLAP_PORT", "55433")),
        "dbname": os.getenv("OLAP_DB", "novashop_olap"),
        "user": os.getenv("OLAP_USER", "novashop_admin"),
        "password": os.environ["OLAP_PASSWORD"],
    }


def publish_metrics() -> dict[str, int]:
    root = Path(os.getenv("NOVASHOP_ROOT", Path.cwd())).resolve()
    events = read_metric_events(root / "logs" / "etl_log.csv")
    backup_events = read_backup_events(root / "logs" / "backup_log.csv")
    with psycopg.connect(**_connection_kwargs()) as connection:
        connection.execute("CREATE SCHEMA IF NOT EXISTS ops")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS ops.etl_events (
                event_id text PRIMARY KEY,
                event_at timestamptz NOT NULL,
                pipeline text NOT NULL,
                step text NOT NULL,
                lot text NOT NULL,
                duration_s numeric(12,3) NOT NULL CHECK (duration_s >= 0),
                processed_rows bigint NOT NULL CHECK (processed_rows >= 0),
                rejected_rows bigint NOT NULL CHECK (rejected_rows >= 0),
                status text NOT NULL CHECK (status IN ('ok', 'skip', 'error')),
                published_at timestamptz NOT NULL DEFAULT now()
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS ops.backup_events (
                event_id text PRIMARY KEY,
                event_at timestamptz NOT NULL,
                event_type text NOT NULL,
                file_name text NOT NULL,
                duration_s numeric(12,3) NOT NULL CHECK (duration_s >= 0),
                size_bytes bigint NOT NULL CHECK (size_bytes >= 0),
                status text NOT NULL CHECK (status IN ('SUCCESS', 'ERROR')),
                sha256 text NOT NULL,
                published_at timestamptz NOT NULL DEFAULT now()
            )
            """
        )
        if events:
            with connection.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO ops.etl_events (
                        event_id, event_at, pipeline, step, lot, duration_s,
                        processed_rows, rejected_rows, status
                    ) VALUES (
                        %(event_id)s, %(event_at)s, %(pipeline)s, %(step)s, %(lot)s,
                        %(duration_s)s, %(processed_rows)s, %(rejected_rows)s, %(status)s
                    )
                    ON CONFLICT (event_id) DO NOTHING
                    """,
                    events,
                )
        if backup_events:
            with connection.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO ops.backup_events (
                        event_id, event_at, event_type, file_name, duration_s,
                        size_bytes, status, sha256
                    ) VALUES (
                        %(event_id)s, %(event_at)s, %(event_type)s, %(file_name)s,
                        %(duration_s)s, %(size_bytes)s, %(status)s, %(sha256)s
                    )
                    ON CONFLICT (event_id) DO NOTHING
                    """,
                    backup_events,
                )
        connection.execute(
            """
            CREATE OR REPLACE VIEW ops.v_sla_pipeline AS
            SELECT
                max(event_at) FILTER (WHERE status = 'ok') AS last_success_at,
                round(
                    100.0 * count(*) FILTER (WHERE status = 'ok')
                    / NULLIF(count(*) FILTER (WHERE status IN ('ok', 'error')), 0),
                    2
                ) AS success_rate_pct,
                round(avg(duration_s) FILTER (WHERE status = 'ok'), 3) AS average_step_duration_s,
                round(
                    100.0 * sum(rejected_rows)
                    / NULLIF(sum(processed_rows), 0),
                    4
                ) AS rejection_rate_pct,
                count(*) FILTER (WHERE status = 'error') AS error_count
            FROM ops.etl_events
            WHERE event_at >= now() - interval '30 days'
            """
        )
        connection.execute(
            """
            CREATE OR REPLACE VIEW ops.v_warehouse_counts AS
            SELECT 'dim_categorie'::text AS object_name, count(*)::bigint AS row_count FROM olap.dim_categorie
            UNION ALL SELECT 'dim_client', count(*) FROM olap.dim_client
            UNION ALL SELECT 'dim_date', count(*) FROM olap.dim_date
            UNION ALL SELECT 'dim_produit', count(*) FROM olap.dim_produit
            UNION ALL SELECT 'fct_ventes', count(*) FROM olap.fct_ventes
            """
        )
        connection.execute(
            """
            CREATE OR REPLACE VIEW ops.v_data_freshness AS
            SELECT
                max(date_traitement) AS last_treatment_at,
                extract(epoch FROM (now() - max(date_traitement))) / 3600 AS freshness_hours
            FROM (
                SELECT date_traitement FROM oltp_source.categories
                UNION ALL SELECT date_traitement FROM oltp_source.clients
                UNION ALL SELECT date_traitement FROM oltp_source.produits
                UNION ALL SELECT date_traitement FROM oltp_source.ventes
            ) AS treatments
            """
        )
        connection.execute(
            """
            CREATE OR REPLACE VIEW ops.v_backup_status AS
            SELECT
                max(event_at) FILTER (
                    WHERE event_type = 'full' AND status = 'SUCCESS'
                ) AS last_full_backup_at,
                max(event_at) FILTER (
                    WHERE event_type = 'snapshots' AND status = 'SUCCESS'
                ) AS last_snapshots_backup_at,
                max(event_at) FILTER (
                    WHERE event_type LIKE 'restore_%' AND status = 'SUCCESS'
                ) AS last_restore_test_at,
                round(
                    100.0 * count(*) FILTER (WHERE status = 'SUCCESS')
                    / NULLIF(count(*), 0),
                    2
                ) AS success_rate_pct,
                count(*) FILTER (WHERE status = 'ERROR') AS error_count
            FROM ops.backup_events
            WHERE event_at >= now() - interval '30 days'
            """
        )
    return {"events_read": len(events), "backup_events_read": len(backup_events)}


if __name__ == "__main__":
    print(publish_metrics())
