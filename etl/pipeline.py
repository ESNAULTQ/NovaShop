from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import time
from typing import Callable

from etl.config import Settings
from etl.database import Database
from etl.models import TransformResult
from etl.runlog import ETLLogger, write_rejects
from etl.transform import (
    read_csv,
    transform_categories,
    transform_clients,
    transform_products,
    transform_sales,
)


PIPELINE_NAME = "novashop_pipeline"
TASK_ID = "load_oltp"
FILE_ORDER = ["categories", "clients", "produits", "ventes"]


def run_lot(settings: Settings, lot: str) -> dict[str, dict[str, int | str]]:
    if not lot or Path(lot).name != lot or not lot.startswith("lot"):
        raise ValueError(f"invalid_lot={lot!r}")
    lot_directory = settings.root / lot
    if not lot_directory.is_dir():
        raise FileNotFoundError(f"lot_directory_not_found={lot_directory}")

    logger = ETLLogger(settings.root / "logs" / "etl_log.csv")
    database = Database(settings.connection_kwargs)
    summary: dict[str, dict[str, int | str]] = {}
    try:
        for table in FILE_ORDER:
            path = lot_directory / f"{table}.csv"
            if not path.exists():
                if table == "ventes":
                    _log_skip(logger, settings.root, lot, path, table)
                    summary[table] = {"status": "skip", "reason": "source_absente"}
                    continue
                raise FileNotFoundError(f"required_source_not_found={path}")
            summary[table] = _process_file(database, logger, settings.root, lot, table, path)
    finally:
        database.close()
    return summary


def _process_file(
    database: Database,
    logger: ETLLogger,
    root: Path,
    lot: str,
    table: str,
    path: Path,
) -> dict[str, int | str]:
    started_at = datetime.now(timezone.utc)
    monotonic_start = time.monotonic()
    source_relative = str(path.relative_to(root))
    lines_read = 0
    rejected = 0
    try:
        frame = read_csv(str(path))
        lines_read = len(frame)
        with database.transaction():
            result = _transform(table, frame, started_at, database)
            rejected = len(result.rejects)
            stats = database.load(table, result.valid)
        reject_path = write_rejects(
            result.rejects,
            root=root,
            lot=lot,
            source_name=path.name,
            treatment_time=started_at,
        )
        finished_at = datetime.now(timezone.utc)
        details = {
            "inserted": stats.inserted,
            "updated": stats.updated,
            "ignored": stats.ignored,
            "duplicates_removed": result.duplicates_removed,
            "reject_file": str(reject_path.relative_to(root)) if reject_path else None,
        }
        logger.append(
            _log_record(
                treatment_time=started_at,
                step=TASK_ID,
                source=source_relative,
                target=f"oltp.{table}",
                started_at=started_at,
                finished_at=finished_at,
                duration=time.monotonic() - monotonic_start,
                processed=result.lines_read,
                rejected=rejected,
                status="ok",
                message=json.dumps(details, ensure_ascii=False, sort_keys=True),
            )
        )
        return {"status": "ok", "processed": result.lines_read, "rejected": rejected, **details}
    except Exception as error:
        finished_at = datetime.now(timezone.utc)
        logger.append(
            _log_record(
                treatment_time=started_at,
                step=TASK_ID,
                source=source_relative,
                target=f"oltp.{table}",
                started_at=started_at,
                finished_at=finished_at,
                duration=time.monotonic() - monotonic_start,
                processed=lines_read,
                rejected=rejected,
                status="error",
                message=f"{type(error).__name__}: {error}",
            )
        )
        raise


def _transform(table: str, frame, treatment_time: datetime, database: Database) -> TransformResult:
    transforms: dict[str, Callable[[], TransformResult]] = {
        "categories": lambda: transform_categories(frame, treatment_time),
        "clients": lambda: transform_clients(frame, treatment_time),
        "produits": lambda: transform_products(frame, treatment_time, database.category_ids()),
        "ventes": lambda: transform_sales(
            frame,
            treatment_time,
            database.client_ids(),
            database.product_prices(),
        ),
    }
    return transforms[table]()


def _log_skip(logger: ETLLogger, root: Path, lot: str, path: Path, table: str) -> None:
    now = datetime.now(timezone.utc)
    logger.append(
        _log_record(
            treatment_time=now,
            step=TASK_ID,
            source=str(path.relative_to(root)),
            target=f"oltp.{table}",
            started_at=now,
            finished_at=now,
            duration=0.0,
            processed=0,
            rejected=0,
            status="skip",
            message="source_absente_attendue_pour_ce_lot",
        )
    )


def _log_record(
    *,
    treatment_time: datetime,
    step: str,
    source: str,
    target: str,
    started_at: datetime,
    finished_at: datetime,
    duration: float,
    processed: int,
    rejected: int,
    status: str,
    message: str,
) -> dict[str, object]:
    return {
        "date_traitement": treatment_time.isoformat(),
        "pipeline": PIPELINE_NAME,
        "etape": step,
        "fichier_entree": source,
        "cible": target,
        "heure_debut": started_at.isoformat(),
        "heure_fin": finished_at.isoformat(),
        "duree_s": f"{duration:.3f}",
        "lignes_traitees": processed,
        "lignes_rejetees": rejected,
        "statut": status,
        "message": message,
    }

