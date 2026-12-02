from __future__ import annotations

import csv
from datetime import datetime
import fcntl
import os
from pathlib import Path

import pandas as pd


LOG_COLUMNS = [
    "date_traitement",
    "pipeline",
    "etape",
    "fichier_entree",
    "cible",
    "heure_debut",
    "heure_fin",
    "duree_s",
    "lignes_traitees",
    "lignes_rejetees",
    "statut",
    "message",
]


class ETLLogger:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, record: dict[str, object]) -> None:
        missing = [column for column in LOG_COLUMNS if column not in record]
        if missing:
            raise ValueError(f"missing_log_columns={missing}")
        descriptor = os.open(self.path, os.O_APPEND | os.O_CREAT | os.O_RDWR, 0o600)
        with os.fdopen(descriptor, "a+", encoding="utf-8", newline="") as stream:
            self.path.chmod(0o600)
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            stream.seek(0, 2)
            write_header = stream.tell() == 0
            writer = csv.DictWriter(stream, fieldnames=LOG_COLUMNS)
            if write_header:
                writer.writeheader()
            writer.writerow({column: record[column] for column in LOG_COLUMNS})
            stream.flush()
            fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def write_rejects(
    rejects: pd.DataFrame,
    *,
    root: Path,
    lot: str,
    source_name: str,
    treatment_time: datetime,
) -> Path | None:
    if rejects.empty:
        return None
    target_directory = root / "rejets" / lot
    target_directory.mkdir(parents=True, exist_ok=True)
    stamp = treatment_time.strftime("%Y%m%dT%H%M%S%fZ")
    path = target_directory / f"{Path(source_name).stem}_rejets_{stamp}.csv"
    enriched = rejects.copy()
    enriched.insert(0, "fichier_entree", f"{lot}/{source_name}")
    enriched.insert(0, "lot", lot)
    enriched.insert(0, "date_traitement", treatment_time.isoformat())
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as stream:
        enriched.to_csv(stream, index=False)
    path.chmod(0o600)
    return path

