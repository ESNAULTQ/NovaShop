from __future__ import annotations

import os
import re
from dataclasses import dataclass

import psycopg
from psycopg import sql


ROLE_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


@dataclass(frozen=True)
class Database:
    host: str
    port: int
    name: str
    admin_user: str
    admin_password: str

    def connect(self, user: str | None = None, password: str | None = None):
        return psycopg.connect(
            host=self.host,
            port=self.port,
            dbname=self.name,
            user=user or self.admin_user,
            password=password or self.admin_password,
            connect_timeout=5,
        )


def _required(name: str) -> str:
    value = os.getenv(name, "")
    if not value:
        raise ValueError(f"missing_environment_variable={name}")
    return value


def _role_name(name: str) -> str:
    value = _required(name)
    if not ROLE_NAME.fullmatch(value):
        raise ValueError(f"invalid_postgresql_role_name={name}")
    return value


def _databases() -> tuple[Database, Database]:
    oltp = Database(
        os.getenv("OLTP_HOST", "localhost"),
        int(os.getenv("OLTP_PORT", "55432")),
        os.getenv("OLTP_DB", "novashop_oltp"),
        os.getenv("OLTP_USER", "novashop_admin"),
        _required("OLTP_PASSWORD"),
    )
    olap = Database(
        os.getenv("OLAP_HOST", "localhost"),
        int(os.getenv("OLAP_PORT", "55433")),
        os.getenv("OLAP_DB", "novashop_olap"),
        os.getenv("OLAP_USER", "novashop_admin"),
        _required("OLAP_PASSWORD"),
    )
    return oltp, olap


def _ensure_group(connection: psycopg.Connection, role: str) -> None:
    connection.execute(
        sql.SQL(
            "DO $$ BEGIN CREATE ROLE {} NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$"
        ).format(sql.Identifier(role))
    )
    connection.execute(
        sql.SQL(
            "ALTER ROLE {} NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION"
        ).format(sql.Identifier(role))
    )


def _ensure_login(
    connection: psycopg.Connection, username: str, password: str, group: str
) -> None:
    connection.execute(
        sql.SQL(
            "DO $$ BEGIN CREATE ROLE {} LOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$"
        ).format(sql.Identifier(username))
    )
    connection.execute(
        sql.SQL(
            "ALTER ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD {}"
        ).format(sql.Identifier(username), sql.Literal(password))
    )
    connection.execute(
        sql.SQL("GRANT {} TO {}").format(
            sql.Identifier(group), sql.Identifier(username)
        )
    )


def _grant_engineer(
    connection: psycopg.Connection, database: Database, schemas: tuple[str, ...]
) -> None:
    connection.execute(
        sql.SQL("GRANT CONNECT ON DATABASE {} TO novashop_engineer").format(
            sql.Identifier(database.name)
        )
    )
    for schema in schemas:
        schema_id = sql.Identifier(schema)
        connection.execute(
            sql.SQL("GRANT USAGE, CREATE ON SCHEMA {} TO novashop_engineer").format(
                schema_id
            )
        )
        connection.execute(
            sql.SQL("GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA {} TO novashop_engineer").format(
                schema_id
            )
        )
        connection.execute(
            sql.SQL("GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA {} TO novashop_engineer").format(
                schema_id
            )
        )
        connection.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA {} "
                "GRANT ALL PRIVILEGES ON TABLES TO novashop_engineer"
            ).format(sql.Identifier(database.admin_user), schema_id)
        )
        connection.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA {} "
                "GRANT ALL PRIVILEGES ON SEQUENCES TO novashop_engineer"
            ).format(sql.Identifier(database.admin_user), schema_id)
        )


def _grant_analyst(
    connection: psycopg.Connection, database: Database, schemas: tuple[str, ...]
) -> None:
    connection.execute(
        sql.SQL("GRANT CONNECT ON DATABASE {} TO novashop_analyst").format(
            sql.Identifier(database.name)
        )
    )
    for schema in schemas:
        schema_id = sql.Identifier(schema)
        connection.execute(
            sql.SQL("GRANT USAGE ON SCHEMA {} TO novashop_analyst").format(schema_id)
        )
        connection.execute(
            sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO novashop_analyst").format(
                schema_id
            )
        )
        connection.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA {} "
                "GRANT SELECT ON TABLES TO novashop_analyst"
            ).format(sql.Identifier(database.admin_user), schema_id)
        )


def apply_security() -> None:
    engineer = _role_name("ENGINEER_USERNAME")
    analyst = _role_name("ANALYST_USERNAME")
    metabase = _role_name("METABASE_OLAP_USERNAME")
    oltp, olap = _databases()

    with oltp.connect() as connection:
        _ensure_group(connection, "novashop_engineer")
        _ensure_login(connection, engineer, _required("ENGINEER_PASSWORD"), "novashop_engineer")
        _grant_engineer(connection, oltp, ("oltp",))

    with olap.connect() as connection:
        _ensure_group(connection, "novashop_engineer")
        _ensure_group(connection, "novashop_analyst")
        _ensure_login(connection, engineer, _required("ENGINEER_PASSWORD"), "novashop_engineer")
        _ensure_login(connection, analyst, _required("ANALYST_PASSWORD"), "novashop_analyst")
        _ensure_login(connection, metabase, _required("METABASE_OLAP_PASSWORD"), "novashop_analyst")
        _grant_engineer(connection, olap, ("olap", "snapshots", "staging", "ops"))
        _grant_analyst(connection, olap, ("olap", "ops"))


def _expect_denied(action, label: str) -> None:
    try:
        action()
    except psycopg.Error:
        return
    raise AssertionError(f"permission_should_be_denied={label}")


def _exercise_engineer_permissions(
    connection: psycopg.Connection,
    *,
    schema: str,
    existing_table: str,
    update_statement: str,
) -> None:
    """Exercise SELECT, INSERT, UPDATE, DELETE, CREATE and DROP without changing data."""
    table = sql.Identifier(schema, existing_table)
    probe = sql.Identifier(schema, f"security_probe_{os.getpid()}")
    connection.execute(sql.SQL("SELECT count(*) FROM {}").format(table)).fetchone()
    connection.execute(sql.SQL("INSERT INTO {} SELECT * FROM {} WHERE false").format(table, table))
    connection.execute(update_statement)
    connection.execute(sql.SQL("DELETE FROM {} WHERE false").format(table))
    connection.execute(
        sql.SQL("CREATE TABLE {} (probe_id integer PRIMARY KEY)").format(probe)
    )
    connection.execute(sql.SQL("INSERT INTO {} VALUES (1)").format(probe))
    connection.execute(sql.SQL("DROP TABLE {}").format(probe))
    connection.rollback()


def _exercise_read_only_permissions(
    connection: psycopg.Connection,
    *,
    schema: str,
    existing_table: str,
    update_statement: str,
    label: str,
    future_table: str,
) -> None:
    """Prove that a read-only identity cannot mutate data or create objects."""
    table = sql.Identifier(schema, existing_table)
    future_table_id = sql.Identifier(schema, future_table)
    connection.execute(sql.SQL("SELECT count(*) FROM {}").format(table)).fetchone()
    connection.execute(sql.SQL("SELECT count(*) FROM {}").format(future_table_id)).fetchone()
    denied_actions = (
        (
            "insert",
            lambda: connection.execute(
                sql.SQL("INSERT INTO {} SELECT * FROM {} WHERE false").format(table, table)
            ),
        ),
        ("update", lambda: connection.execute(update_statement)),
        ("delete", lambda: connection.execute(sql.SQL("DELETE FROM {} WHERE false").format(table))),
        (
            "create",
            lambda: connection.execute(
                sql.SQL("CREATE TABLE {} (probe_id integer)").format(
                    sql.Identifier(schema, f"security_probe_{label}_{os.getpid()}")
                )
            ),
        ),
        (
            "drop",
            lambda: connection.execute(sql.SQL("DROP TABLE {}").format(future_table_id)),
        ),
    )
    for action_name, action in denied_actions:
        _expect_denied(action, f"{label}_{action_name}_on_{schema}")
        connection.rollback()


def test_security() -> dict[str, str]:
    engineer = _role_name("ENGINEER_USERNAME")
    analyst = _role_name("ANALYST_USERNAME")
    metabase = _role_name("METABASE_OLAP_USERNAME")
    oltp, olap = _databases()

    with oltp.connect(engineer, _required("ENGINEER_PASSWORD")) as connection:
        _exercise_engineer_permissions(
            connection,
            schema="oltp",
            existing_table="categories",
            update_statement="UPDATE oltp.categories SET libelle = libelle WHERE false",
        )

    _expect_denied(
        lambda: oltp.connect(analyst, _required("ANALYST_PASSWORD")),
        "analyst_login_on_oltp",
    )

    with olap.connect(engineer, _required("ENGINEER_PASSWORD")) as connection:
        _exercise_engineer_permissions(
            connection,
            schema="olap",
            existing_table="dim_categorie",
            update_statement="UPDATE olap.dim_categorie SET libelle = libelle WHERE false",
        )

    future_table = f"security_future_probe_{os.getpid()}"
    with olap.connect() as connection:
        connection.execute(
            sql.SQL("CREATE TABLE {} (probe_id integer PRIMARY KEY)").format(
                sql.Identifier("olap", future_table)
            )
        )
    try:
        for username, password_name, label in (
            (analyst, "ANALYST_PASSWORD", "analyst"),
            (metabase, "METABASE_OLAP_PASSWORD", "metabase"),
        ):
            with olap.connect(username, _required(password_name)) as connection:
                _exercise_read_only_permissions(
                    connection,
                    schema="olap",
                    existing_table="dim_categorie",
                    update_statement="UPDATE olap.dim_categorie SET libelle = libelle WHERE false",
                    label=label,
                    future_table=future_table,
                )
                connection.execute("SELECT * FROM ops.v_sla_pipeline").fetchone()
                connection.rollback()
    finally:
        with olap.connect() as connection:
            connection.execute(
                sql.SQL("DROP TABLE IF EXISTS {}").format(
                    sql.Identifier("olap", future_table)
                )
            )

    return {
        "engineer_oltp": "read_write_ok",
        "engineer_olap": "read_write_ok",
        "analyst_oltp": "login_denied",
        "analyst_olap": "read_only_ok",
        "metabase_olap": "read_only_ok",
    }


if __name__ == "__main__":
    mode = os.getenv("SECURITY_MODE", "apply")
    if mode == "apply":
        apply_security()
        print("security_roles_applied")
    elif mode == "test":
        print(test_security())
    else:
        raise ValueError("SECURITY_MODE must be 'apply' or 'test'")
