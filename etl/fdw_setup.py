"""Configure a least-privilege postgres_fdw bridge from OLAP to OLTP."""

import os

import psycopg
from psycopg import sql


SOURCE_TABLES = ("categories", "clients", "produits", "ventes")


def main() -> int:
    oltp_host = os.getenv("OLTP_HOST", "postgres-oltp")
    oltp_port = int(os.getenv("OLTP_PORT", "5432"))
    oltp_db = os.environ["OLTP_DB"]
    oltp_admin = os.environ["OLTP_USER"]
    oltp_admin_password = os.environ["OLTP_PASSWORD"]
    fdw_user = os.environ["OLTP_FDW_USER"]
    fdw_password = os.environ["OLTP_FDW_PASSWORD"]

    olap_host = os.getenv("OLAP_HOST", "postgres-olap")
    olap_port = int(os.getenv("OLAP_PORT", "5432"))
    olap_db = os.environ["OLAP_DB"]
    olap_user = os.environ["OLAP_USER"]
    olap_password = os.environ["OLAP_PASSWORD"]

    with psycopg.connect(
        host=oltp_host,
        port=oltp_port,
        dbname=oltp_db,
        user=oltp_admin,
        password=oltp_admin_password,
        autocommit=True,
    ) as connection:
        _configure_reader(connection, fdw_user, fdw_password, oltp_db)

    with psycopg.connect(
        host=olap_host,
        port=olap_port,
        dbname=olap_db,
        user=olap_user,
        password=olap_password,
        autocommit=True,
    ) as connection:
        _configure_foreign_tables(
            connection,
            olap_user=olap_user,
            source_host=oltp_host,
            source_port=oltp_port,
            source_database=oltp_db,
            source_user=fdw_user,
            source_password=fdw_password,
        )

    print("FDW ready: olap.oltp_source -> oltp.oltp (read only)")
    return 0


def _configure_reader(
    connection: psycopg.Connection,
    username: str,
    password: str,
    database: str,
) -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (username,))
        if cursor.fetchone() is None:
            cursor.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                    sql.Identifier(username), sql.Literal(password)
                )
            )
        else:
            cursor.execute(
                sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(
                    sql.Identifier(username), sql.Literal(password)
                )
            )
        cursor.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(database), sql.Identifier(username)
            )
        )
        cursor.execute(
            sql.SQL("GRANT USAGE ON SCHEMA oltp TO {}").format(sql.Identifier(username))
        )
        cursor.execute(
            sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA oltp TO {}").format(
                sql.Identifier(username)
            )
        )
        cursor.execute(
            sql.SQL(
                "ALTER DEFAULT PRIVILEGES IN SCHEMA oltp GRANT SELECT ON TABLES TO {}"
            ).format(sql.Identifier(username))
        )


def _configure_foreign_tables(
    connection: psycopg.Connection,
    *,
    olap_user: str,
    source_host: str,
    source_port: int,
    source_database: str,
    source_user: str,
    source_password: str,
) -> None:
    with connection.cursor() as cursor:
        cursor.execute("CREATE EXTENSION IF NOT EXISTS postgres_fdw")
        cursor.execute(
            sql.SQL(
                """
                CREATE SERVER IF NOT EXISTS oltp_server
                FOREIGN DATA WRAPPER postgres_fdw
                OPTIONS (host {}, port {}, dbname {})
                """
            ).format(
                sql.Literal(source_host),
                sql.Literal(str(source_port)),
                sql.Literal(source_database),
            )
        )
        cursor.execute(
            sql.SQL("DROP USER MAPPING IF EXISTS FOR {} SERVER oltp_server").format(
                sql.Identifier(olap_user)
            )
        )
        cursor.execute(
            sql.SQL(
                "CREATE USER MAPPING FOR {} SERVER oltp_server OPTIONS (user {}, password {})"
            ).format(
                sql.Identifier(olap_user),
                sql.Literal(source_user),
                sql.Literal(source_password),
            )
        )
        cursor.execute("CREATE SCHEMA IF NOT EXISTS oltp_source")
        cursor.execute(
            """
            SELECT count(*)
            FROM information_schema.foreign_tables
            WHERE foreign_table_schema = 'oltp_source'
            """
        )
        if cursor.fetchone()[0] == 0:
            tables = sql.SQL(", ").join(sql.Identifier(table) for table in SOURCE_TABLES)
            cursor.execute(
                sql.SQL(
                    "IMPORT FOREIGN SCHEMA oltp LIMIT TO ({}) FROM SERVER oltp_server INTO oltp_source"
                ).format(tables)
            )


if __name__ == "__main__":
    raise SystemExit(main())
