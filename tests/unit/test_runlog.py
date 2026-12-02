import csv
from datetime import datetime, timezone

import pandas as pd

from etl.runlog import ETLLogger, LOG_COLUMNS, write_rejects
from etl.pipeline import PIPELINE_NAME, TASK_ID, _log_record


def test_etl_logger_writes_one_header_and_appends(tmp_path) -> None:
    path = tmp_path / "logs" / "etl_log.csv"
    logger = ETLLogger(path)
    record = {column: "value" for column in LOG_COLUMNS}

    logger.append(record)
    logger.append(record)

    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 2
    assert list(rows[0]) == LOG_COLUMNS

    now = datetime.now(timezone.utc)
    airflow_record = _log_record(
        treatment_time=now,
        step=TASK_ID,
        source="lot2/clients.csv",
        target="oltp.clients",
        started_at=now,
        finished_at=now,
        duration=0,
        processed=0,
        rejected=0,
        status="ok",
        message="test",
    )
    assert airflow_record["pipeline"] == "novashop_pipeline" == PIPELINE_NAME
    assert airflow_record["etape"] == "load_oltp"


def test_reject_file_contains_traceability_columns(tmp_path) -> None:
    rejects = pd.DataFrame(
        [{"numero_ligne": 2, "motif": "invalid_email", "email": "bad"}]
    )
    treatment_time = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)

    path = write_rejects(
        rejects,
        root=tmp_path,
        lot="lot1",
        source_name="clients.csv",
        treatment_time=treatment_time,
    )

    assert path is not None
    written = pd.read_csv(path, dtype=str)
    assert written.iloc[0]["lot"] == "lot1"
    assert written.iloc[0]["fichier_entree"] == "lot1/clients.csv"
    assert written.iloc[0]["motif"] == "invalid_email"

