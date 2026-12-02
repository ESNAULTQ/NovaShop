from __future__ import annotations

import pendulum
from airflow.sdk import dag, task

from callbacks import notify_slack_failure


@dag(
    dag_id="novashop_alert_test",
    description="Échec contrôlé sans écriture pour valider l'alerte Slack",
    schedule=None,
    start_date=pendulum.datetime(2026, 12, 1, tz="Europe/Paris"),
    catchup=False,
    tags=["novashop", "operations", "test"],
)
def novashop_alert_test():
    @task(
        task_id="controlled_failure",
        retries=0,
        on_failure_callback=notify_slack_failure,
    )
    def controlled_failure() -> None:
        raise RuntimeError("controlled_failure_for_slack_test")

    controlled_failure()


novashop_alert_test()
