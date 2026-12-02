import os

import psycopg
import pytest


@pytest.fixture(scope="module")
def olap_connection():
    with psycopg.connect(
        host=os.getenv("OLAP_HOST", "postgres-olap"),
        port=int(os.getenv("OLAP_PORT", "5432")),
        dbname=os.getenv("OLAP_DB", "novashop_olap"),
        user=os.getenv("OLAP_USER", "novashop_admin"),
        password=os.environ["OLAP_PASSWORD"],
    ) as database_connection:
        yield database_connection


@pytest.mark.integration
@pytest.mark.day2
def test_day2_expected_cardinalities(olap_connection) -> None:
    expected = {
        "dim_client": 595,
        "dim_produit": 95,
        "dim_categorie": 9,
        "fct_ventes": 5000,
    }
    with olap_connection.cursor() as cursor:
        for table, count in expected.items():
            cursor.execute(f"SELECT count(*) FROM olap.{table}")
            assert cursor.fetchone()[0] == count


@pytest.mark.integration
@pytest.mark.day2
def test_scd2_versions_are_complete_and_unique(olap_connection) -> None:
    with olap_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                count(*) FILTER (WHERE is_current),
                count(*) FILTER (WHERE NOT is_current),
                count(DISTINCT client_id)
            FROM olap.dim_client
            """
        )
        assert cursor.fetchone() == (550, 45, 550)
        cursor.execute(
            """
            SELECT
                count(*) FILTER (WHERE is_current),
                count(*) FILTER (WHERE NOT is_current),
                count(DISTINCT produit_id)
            FROM olap.dim_produit
            """
        )
        assert cursor.fetchone() == (85, 10, 85)


@pytest.mark.integration
@pytest.mark.day2
def test_date_dimension_covers_every_sales_day(olap_connection) -> None:
    with olap_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                (SELECT min(date_vente) FROM olap.fct_ventes),
                (SELECT max(date_vente) FROM olap.fct_ventes),
                (SELECT count(*) FROM olap.dim_date)
            """
        )
        first_date, last_date, date_count = cursor.fetchone()
        assert date_count == (last_date - first_date).days + 1


@pytest.mark.integration
@pytest.mark.day2
def test_fact_has_no_orphan_surrogate_keys(olap_connection) -> None:
    with olap_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT count(*)
            FROM olap.fct_ventes f
            LEFT JOIN olap.dim_client c USING (client_sk)
            LEFT JOIN olap.dim_produit p USING (produit_sk)
            LEFT JOIN olap.dim_date d USING (date_id)
            WHERE c.client_sk IS NULL OR p.produit_sk IS NULL OR d.date_id IS NULL
            """
        )
        assert cursor.fetchone()[0] == 0

