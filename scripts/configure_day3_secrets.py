from __future__ import annotations

import base64
import os
from pathlib import Path
import secrets


ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"


def _read_env(path: Path) -> tuple[list[str], set[str]]:
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    keys = {
        line.split("=", 1)[0].strip()
        for line in lines
        if line.strip() and not line.lstrip().startswith("#") and "=" in line
    }
    return lines, keys


def main() -> None:
    lines, existing = _read_env(ENV_PATH)
    generated = {
        "AIRFLOW_DB_PASSWORD": secrets.token_hex(24),
        "AIRFLOW_ADMIN_USERNAME": "admin",
        "AIRFLOW_ADMIN_PASSWORD": secrets.token_hex(24),
        "AIRFLOW_FERNET_KEY": base64.urlsafe_b64encode(os.urandom(32)).decode("ascii"),
        "AIRFLOW_JWT_SECRET": secrets.token_hex(32),
        "METABASE_DB_PASSWORD": secrets.token_hex(24),
        "METABASE_ADMIN_EMAIL": "admin@novashop.local",
        "METABASE_ADMIN_PASSWORD": secrets.token_hex(24),
        "METABASE_OLAP_USERNAME": "novashop_metabase",
        "METABASE_OLAP_PASSWORD": secrets.token_hex(24),
    }
    additions = [(key, value) for key, value in generated.items() if key not in existing]
    if not additions:
        print("day3_secrets_already_configured")
        return

    if lines and lines[-1].strip():
        lines.append("")
    lines.append("# Jour 3 — secrets techniques générés localement. Ne jamais committer.")
    lines.extend(f"{key}={value}" for key, value in additions)

    temporary = ENV_PATH.with_suffix(".tmp")
    temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    temporary.chmod(0o600)
    os.replace(temporary, ENV_PATH)
    ENV_PATH.chmod(0o600)
    print("configured_keys=" + ",".join(key for key, _ in additions))


if __name__ == "__main__":
    main()
