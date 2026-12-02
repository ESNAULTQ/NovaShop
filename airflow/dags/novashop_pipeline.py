from __future__ import annotations

from datetime import timedelta
import json
import os
from pathlib import Path
import subprocess

import pendulum
import psycopg
from airflow.sdk import dag, get_current_context, task

from callbacks import notify_slack_failure


DBT_DIRECTORY = Path("/opt/novashop/dbt")


def _db_connection(prefix: str) -> dict[str, object]:
    return {
        "host": os.environ[f"{prefix}_HOST"],
        "port": int(os.environ[f"{prefix}_PORT"]),
        "dbname": os.environ[f"{prefix}_DB"],
        "user": os.environ[f"{prefix}_USER"],
        "password": os.environ[f"{prefix}_PASSWORD"],
    }


def _run_dbt(*arguments: str) -> None:
    subprocess.run(
        ["dbt", *arguments],
        cwd=DBT_DIRECTORY,
        env=os.environ.copy(),
        check=True,
    )


@dag(
    dag_id="novashop_pipeline",
    description="CSV vers OLTP, snapshots dbt, OLAP, tests et métriques NovaShop",
    schedule="0 6 * * *",
    start_date=pendulum.datetime(2026, 12, 1, tz="Europe/Paris"),
    catchup=False,
    max_active_runs=1,
    tags=["novashop", "etl", "dbt"],
    default_args={
        "retries": 1,
        "retry_delay": timedelta(minutes=5),
        "on_failure_callback": notify_slack_failure,
    },
)
def novashop_pipeline():
    @task(task_id="preflight")
    def preflight() -> dict[str, str]:
        context = get_current_context()
        configuration = dict(getattr(context.get("dag_run"), "conf", {}) or {})
        lot = str(configuration.get("lot", "lot2"))
        if lot not in {"lot1", "lot2"}:
            raise ValueError(f"invalid_lot={lot!r}")
        if configuration.get("force_failure") is True:
            raise RuntimeError("controlled_failure_for_slack_test")
        for prefix in ("OLTP", "OLAP"):
            with psycopg.connect(**_db_connection(prefix)) as connection:
                connection.execute("SELECT 1").fetchone()
        return {"lot": lot}

    @task(task_id="load_oltp")
    def load_oltp(configuration: dict[str, str]) -> str:
        from etl.config import Settings
        from etl.pipeline import run_lot

        summary = run_lot(Settings.from_env(), configuration["lot"])
        return json.dumps(summary, ensure_ascii=False, sort_keys=True)

    @task(task_id="dbt_snapshot")
    def dbt_snapshot(_: str) -> str:
        _run_dbt("snapshot")
        return "snapshot_ok"

    @task(task_id="dbt_build")
    def dbt_build(_: str) -> str:
        _run_dbt("build")
        return "build_ok"

    @task(task_id="dbt_test")
    def dbt_test(_: str) -> str:
        _run_dbt("test")
        return "test_ok"

    @task(task_id="publish_metrics")
    def publish_metrics(_: str) -> dict[str, int]:
        from etl.metrics import publish_metrics as publish

        return publish()

    configuration = preflight()
    loaded = load_oltp(configuration)
    snapshotted = dbt_snapshot(loaded)
    built = dbt_build(snapshotted)
    tested = dbt_test(built)
    publish_metrics(tested)


novashop_pipeline()
