import os

import psycopg
import pytest


@pytest.fixture(scope="module")
def connection():
    with psycopg.connect(
        host=os.getenv("OLTP_HOST", "postgres-oltp"),
        port=int(os.getenv("OLTP_PORT", "5432")),
        dbname=os.getenv("OLTP_DB", "novashop_oltp"),
        user=os.getenv("OLTP_USER", "novashop_admin"),
        password=os.environ["OLTP_PASSWORD"],
    ) as database_connection:
        yield database_connection


@pytest.mark.integration
def test_oltp_cardinalities_match_a_complete_lot_state(connection) -> None:
    accepted_states = {
        (8, 500, 80, 0),
        (9, 550, 85, 5000),
    }
    with connection.cursor() as cursor:
        counts = []
        for table in ("categories", "clients", "produits", "ventes"):
            cursor.execute(f"SELECT count(*) FROM oltp.{table}")
            counts.append(cursor.fetchone()[0])
    assert tuple(counts) in accepted_states


@pytest.mark.integration
def test_lot1_business_constraints(connection) -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM oltp.clients WHERE nom <> upper(nom)")
        assert cursor.fetchone()[0] == 0
        cursor.execute("SELECT count(*) FROM oltp.clients WHERE telephone IS NULL")
        assert cursor.fetchone()[0] == 10
        cursor.execute("SELECT count(*) FROM oltp.clients WHERE code_postal !~ '^[0-9]{5}$'")
        assert cursor.fetchone()[0] == 0
        cursor.execute("SELECT count(*) FROM oltp.clients WHERE code_postal LIKE '0%'")
        assert cursor.fetchone()[0] > 0
        cursor.execute(
            """
            SELECT count(*)
            FROM oltp.produits p
            LEFT JOIN oltp.categories c USING (categorie_id)
            WHERE c.categorie_id IS NULL OR p.prix <= 0
            """
        )
        assert cursor.fetchone()[0] == 0


@pytest.mark.integration
def test_schema_has_expected_primary_and_foreign_keys(connection) -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT count(*)
            FROM information_schema.table_constraints
            WHERE table_schema = 'oltp' AND constraint_type = 'PRIMARY KEY'
            """
        )
        assert cursor.fetchone()[0] == 4
        cursor.execute(
            """
            SELECT count(*)
            FROM information_schema.table_constraints
            WHERE table_schema = 'oltp' AND constraint_type = 'FOREIGN KEY'
            """
        )
        assert cursor.fetchone()[0] == 3

