from __future__ import annotations

import json
import os
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BASE_URL = os.getenv("METABASE_URL", "http://localhost:3000").rstrip("/")


def required(name: str) -> str:
    value = os.getenv(name, "")
    if not value:
        raise ValueError(f"missing_environment_variable={name}")
    return value


def request(
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
    session_id: str | None = None,
) -> Any:
    headers = {"Content-Type": "application/json"}
    if session_id:
        headers["X-Metabase-Session"] = session_id
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = Request(f"{BASE_URL}{path}", data=body, headers=headers, method=method)
    try:
        with urlopen(req, timeout=30) as response:
            content = response.read()
            return json.loads(content) if content else None
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"metabase_http_error status={error.code} path={path} detail={detail}") from error


def wait_until_ready(timeout_s: int = 300) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            health = request("GET", "/api/health")
            if health and health.get("status") == "ok":
                return
        except (URLError, RuntimeError):
            pass
        time.sleep(3)
    raise TimeoutError("metabase_readiness_timeout")


def setup_if_needed() -> None:
    properties = request("GET", "/api/session/properties")
    token = properties.get("setup-token")
    if not token:
        return
    request(
        "POST",
        "/api/setup",
        {
            "token": token,
            "user": {
                "first_name": "NovaShop",
                "last_name": "Admin",
                "email": required("METABASE_ADMIN_EMAIL"),
                "password": required("METABASE_ADMIN_PASSWORD"),
                "site_name": "NovaShop Operations",
            },
            "prefs": {"site_name": "NovaShop Operations", "allow_tracking": False},
            "database": {
                "engine": "postgres",
                "name": "NovaShop OLAP",
                "details": {
                    "host": os.getenv("METABASE_OLAP_HOST", "postgres-olap"),
                    "port": int(os.getenv("METABASE_OLAP_PORT", "5432")),
                    "db": os.getenv("OLAP_DB", "novashop_olap"),
                    "user": required("METABASE_OLAP_USERNAME"),
                    "password": required("METABASE_OLAP_PASSWORD"),
                    "ssl": False,
                },
            },
        },
    )


def login() -> str:
    response = request(
        "POST",
        "/api/session",
        {"username": required("METABASE_ADMIN_EMAIL"), "password": required("METABASE_ADMIN_PASSWORD")},
    )
    return response["id"]


def find_named(items: Any, name: str) -> dict[str, Any] | None:
    entries = items.get("data", items) if isinstance(items, dict) else items
    return next((entry for entry in entries if entry.get("name") == name), None)


def ensure_database(session_id: str) -> int:
    existing = find_named(request("GET", "/api/database", session_id=session_id), "NovaShop OLAP")
    if existing:
        return int(existing["id"])
    database = request(
        "POST", "/api/database",
        {
            "engine": "postgres",
            "name": "NovaShop OLAP",
            "details": {
                "host": os.getenv("METABASE_OLAP_HOST", "postgres-olap"),
                "port": int(os.getenv("METABASE_OLAP_PORT", "5432")),
                "db": os.getenv("OLAP_DB", "novashop_olap"),
                "user": required("METABASE_OLAP_USERNAME"),
                "password": required("METABASE_OLAP_PASSWORD"),
                "ssl": False,
            },
            "is_full_sync": True,
            "is_on_demand": False,
            "schedules": {},
        },
        session_id,
    )
    return int(database["id"])


def ensure_dashboard(session_id: str) -> int:
    name = "NovaShop — Supervision Jour 3"
    existing = find_named(request("GET", "/api/dashboard", session_id=session_id), name)
    if existing:
        return int(existing["id"])
    dashboard = request(
        "POST", "/api/dashboard",
        {"name": name, "description": "SLO de démonstration : pipeline, qualité, sauvegarde et restaurabilité."},
        session_id,
    )
    return int(dashboard["id"])


CARDS = (
    ("Fraîcheur des données (heures)", "SELECT round(freshness_hours::numeric, 2) AS valeur FROM ops.v_data_freshness"),
    ("Taux de réussite pipeline (%)", "SELECT success_rate_pct AS valeur FROM ops.v_sla_pipeline"),
    ("Durée moyenne d'une étape (s)", "SELECT average_step_duration_s AS valeur FROM ops.v_sla_pipeline"),
    ("Taux de rejet (%)", "SELECT rejection_rate_pct AS valeur FROM ops.v_sla_pipeline"),
    ("Erreurs pipeline sur 30 jours", "SELECT error_count AS valeur FROM ops.v_sla_pipeline"),
    ("Sauvegardes réussies (%)", "SELECT success_rate_pct AS valeur FROM ops.v_backup_status"),
    ("Dernier test de restauration (heures)", "SELECT round((extract(epoch FROM (now() - last_restore_test_at)) / 3600)::numeric, 2) AS valeur FROM ops.v_backup_status"),
)


def ensure_cards(session_id: str, database_id: int) -> list[int]:
    existing_cards = request("GET", "/api/card", session_id=session_id)
    card_ids: list[int] = []
    for name, query in CARDS:
        existing = find_named(existing_cards, name)
        if existing:
            card_ids.append(int(existing["id"]))
            continue
        card = request(
            "POST", "/api/card",
            {
                "name": name,
                "display": "scalar",
                "dataset_query": {"database": database_id, "type": "native", "native": {"query": query, "template-tags": {}}},
                "visualization_settings": {},
            },
            session_id,
        )
        card_ids.append(int(card["id"]))
    return card_ids


def attach_cards(session_id: str, dashboard_id: int, card_ids: list[int]) -> None:
    dashboard = request("GET", f"/api/dashboard/{dashboard_id}", session_id=session_id)
    dashcards = list(dashboard.get("dashcards", []))
    attached = {int(card["card_id"]) for card in dashcards if card.get("card_id")}
    for index, card_id in enumerate(card_ids):
        if card_id in attached:
            continue
        dashcards.append(
            {
                "id": -(index + 1),
                "card_id": card_id,
                "row": (index // 3) * 4,
                "col": (index % 3) * 8,
                "size_x": 8,
                "size_y": 4,
                "parameter_mappings": [],
                "visualization_settings": {},
            }
        )
    request(
        "PUT", f"/api/dashboard/{dashboard_id}",
        {"dashcards": dashcards},
        session_id,
    )


def main() -> None:
    wait_until_ready()
    setup_if_needed()
    session_id = login()
    database_id = ensure_database(session_id)
    dashboard_id = ensure_dashboard(session_id)
    cards = ensure_cards(session_id, database_id)
    attach_cards(session_id, dashboard_id, cards)
    dashboard = request("GET", f"/api/dashboard/{dashboard_id}", session_id=session_id)
    if len(dashboard.get("dashcards", [])) != len(CARDS):
        raise AssertionError("metabase_dashboard_card_count_mismatch")
    for card_id in cards:
        result = request("POST", f"/api/card/{card_id}/query", {}, session_id)
        if result.get("status") == "failed" or not result.get("data", {}).get("rows"):
            raise AssertionError(f"metabase_card_query_failed id={card_id}")
    print(f"metabase_dashboard_ready id={dashboard_id} cards={len(CARDS)}")


if __name__ == "__main__":
    main()
