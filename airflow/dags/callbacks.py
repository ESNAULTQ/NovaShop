from __future__ import annotations

import json
import logging
import os
from urllib.request import Request, urlopen


LOGGER = logging.getLogger(__name__)


def notify_slack_failure(context: dict[str, object]) -> None:
    webhook_url = os.getenv("SLACK_WEBHOOK_URL", "").strip()
    if not webhook_url:
        LOGGER.error("slack_webhook_missing")
        return

    task_instance = context.get("task_instance")
    dag_id = getattr(task_instance, "dag_id", context.get("dag_id", "unknown"))
    task_id = getattr(task_instance, "task_id", context.get("task_id", "unknown"))
    try_number = getattr(task_instance, "try_number", context.get("try_number", "unknown"))
    log_url = getattr(task_instance, "log_url", "unavailable")
    logical_date = context.get("logical_date", "unknown")
    environment = os.getenv("NOVASHOP_ENV", "local")

    message = (
        ":red_circle: *NovaShop — échec Airflow*\n"
        f"• Environnement : `{environment}`\n"
        f"• DAG : `{dag_id}`\n"
        f"• Tâche : `{task_id}`\n"
        f"• Tentative : `{try_number}`\n"
        f"• Date logique : `{logical_date}`\n"
        f"• Logs : {log_url}"
    )
    request = Request(
        webhook_url,
        data=json.dumps({"text": message}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            if response.status >= 300:
                raise RuntimeError(f"slack_http_status={response.status}")
        LOGGER.info("slack_failure_notification_sent dag_id=%s task_id=%s", dag_id, task_id)
    except Exception:
        LOGGER.exception("slack_failure_notification_failed dag_id=%s task_id=%s", dag_id, task_id)
