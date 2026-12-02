import csv
from pathlib import Path

from etl.metrics import read_backup_events, read_metric_events


def test_read_metric_events_is_deterministic_and_excludes_message(tmp_path: Path) -> None:
    path = tmp_path / "etl_log.csv"
    columns = [
        "date_traitement", "pipeline", "etape", "fichier_entree", "cible",
        "heure_debut", "heure_fin", "duree_s", "lignes_traitees",
        "lignes_rejetees", "statut", "message",
    ]
    row = {
        "date_traitement": "2026-12-02T09:00:00+00:00",
        "pipeline": "novashop_csv_to_oltp",
        "etape": "load_clients",
        "fichier_entree": "lot2/clients.csv",
        "cible": "oltp.clients",
        "heure_debut": "2026-12-02T09:00:00+00:00",
        "heure_fin": "2026-12-02T09:00:01+00:00",
        "duree_s": "1.000",
        "lignes_traitees": "550",
        "lignes_rejetees": "0",
        "statut": "ok",
        "message": "secret_or_personal_detail_not_exported",
    }
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerow(row)

    first = read_metric_events(path)
    second = read_metric_events(path)

    assert first == second
    assert first[0]["lot"] == "lot2"
    assert first[0]["processed_rows"] == 550
    assert "message" not in first[0]


def test_read_backup_events_keeps_only_safe_operational_fields(tmp_path: Path) -> None:
    path = tmp_path / "backup_log.csv"
    path.write_text(
        "event_at,event_type,file_name,duration_s,size_bytes,status,sha256\n"
        "2026-12-02T13:00:00Z,full,/backups/full/sample.dump,2,1024,SUCCESS,abc123\n",
        encoding="utf-8",
    )

    events = read_backup_events(path)

    assert len(events) == 1
    assert events[0]["file_name"] == "sample.dump"
    assert events[0]["size_bytes"] == 1024
    assert events[0]["status"] == "SUCCESS"
