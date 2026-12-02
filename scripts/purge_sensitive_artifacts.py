from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import tempfile


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _validated_root(value: str) -> Path:
    root = Path(value).resolve()
    if root == Path(root.anchor) or not (root / "README.md").is_file():
        raise ValueError(f"unsafe_project_root={root}")
    return root


def _expired_rejects(root: Path, cutoff: datetime) -> list[Path]:
    reject_root = root / "rejets"
    if not reject_root.exists():
        return []
    return sorted(
        path
        for path in reject_root.glob("*/*_rejets_*.csv")
        if datetime.fromtimestamp(path.stat().st_mtime, timezone.utc) < cutoff
    )


def _retained_log_rows(path: Path, cutoff: datetime) -> tuple[list[str], list[dict[str, str]], int]:
    if not path.exists():
        return [], [], 0
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        fieldnames = list(reader.fieldnames or [])
        if "date_traitement" not in fieldnames:
            raise ValueError("etl_log_missing_date_traitement")
        rows = list(reader)
    retained: list[dict[str, str]] = []
    expired = 0
    for row in rows:
        try:
            is_expired = _parse_datetime(row["date_traitement"]) < cutoff
        except (TypeError, ValueError):
            is_expired = False
        if is_expired:
            expired += 1
        else:
            retained.append(row)
    return fieldnames, retained, expired


def _rewrite_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary_name, 0o600)
        os.replace(temporary_name, path)
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Audit or purge expired NovaShop rejects and ETL log rows."
    )
    parser.add_argument("--apply", action="store_true", help="apply the purge; default is dry-run")
    parser.add_argument("--root", default=os.getenv("NOVASHOP_ROOT", Path.cwd()))
    parser.add_argument(
        "--retention-days",
        type=int,
        default=int(os.getenv("RGPD_RETENTION_DAYS", "30")),
    )
    arguments = parser.parse_args()
    if arguments.retention_days < 1:
        raise ValueError("retention_days_must_be_positive")

    root = _validated_root(str(arguments.root))
    cutoff = datetime.now(timezone.utc) - timedelta(days=arguments.retention_days)
    rejects = _expired_rejects(root, cutoff)
    log_path = root / "logs" / "etl_log.csv"
    fieldnames, retained_rows, expired_log_rows = _retained_log_rows(log_path, cutoff)

    if arguments.apply:
        for path in rejects:
            path.unlink()
        if expired_log_rows:
            _rewrite_csv(log_path, fieldnames, retained_rows)

    mode = "apply" if arguments.apply else "dry-run"
    print(
        f"privacy_purge mode={mode} retention_days={arguments.retention_days} "
        f"reject_files={len(rejects)} etl_log_rows={expired_log_rows}"
    )


if __name__ == "__main__":
    main()
