from __future__ import annotations

from decimal import Decimal
from typing import Iterable

import pandas as pd
import psycopg

from etl.models import LoadStats


UPSERT_SQL = {
    "categories": """
        INSERT INTO oltp.categories
            (categorie_id, libelle, updated_at, date_traitement)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (categorie_id) DO UPDATE SET
            libelle = EXCLUDED.libelle,
            updated_at = EXCLUDED.updated_at,
            date_traitement = EXCLUDED.date_traitement
        WHERE EXCLUDED.updated_at > oltp.categories.updated_at
    """,
    "clients": """
        INSERT INTO oltp.clients
            (client_id, nom, prenom, email, telephone, adresse, ville, code_postal,
             date_naissance, updated_at, date_traitement)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (client_id) DO UPDATE SET
            nom = EXCLUDED.nom,
            prenom = EXCLUDED.prenom,
            email = EXCLUDED.email,
            telephone = EXCLUDED.telephone,
            adresse = EXCLUDED.adresse,
            ville = EXCLUDED.ville,
            code_postal = EXCLUDED.code_postal,
            date_naissance = EXCLUDED.date_naissance,
            updated_at = EXCLUDED.updated_at,
            date_traitement = EXCLUDED.date_traitement
        WHERE EXCLUDED.updated_at > oltp.clients.updated_at
    """,
    "produits": """
        INSERT INTO oltp.produits
            (produit_id, libelle, categorie_id, prix, updated_at, date_traitement)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (produit_id) DO UPDATE SET
            libelle = EXCLUDED.libelle,
            categorie_id = EXCLUDED.categorie_id,
            prix = EXCLUDED.prix,
            updated_at = EXCLUDED.updated_at,
            date_traitement = EXCLUDED.date_traitement
        WHERE EXCLUDED.updated_at > oltp.produits.updated_at
    """,
    "ventes": """
        INSERT INTO oltp.ventes
            (vente_id, date_vente, client_id, produit_id, quantite, montant, date_traitement)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (vente_id) DO NOTHING
    """,
}

ID_COLUMNS = {
    "categories": "categorie_id",
    "clients": "client_id",
    "produits": "produit_id",
    "ventes": "vente_id",
}


class Database:
    def __init__(self, connection_kwargs: dict[str, object]) -> None:
        self.connection = psycopg.connect(**connection_kwargs, autocommit=True)

    def close(self) -> None:
        self.connection.close()

    def transaction(self):
        return self.connection.transaction()

    def category_ids(self) -> set[int]:
        with self.connection.cursor() as cursor:
            cursor.execute("SELECT categorie_id FROM oltp.categories")
            return {row[0] for row in cursor.fetchall()}

    def client_ids(self) -> set[int]:
        with self.connection.cursor() as cursor:
            cursor.execute("SELECT client_id FROM oltp.clients")
            return {row[0] for row in cursor.fetchall()}

    def product_prices(self) -> dict[int, Decimal]:
        with self.connection.cursor() as cursor:
            cursor.execute("SELECT produit_id, prix FROM oltp.produits")
            return {row[0]: row[1] for row in cursor.fetchall()}

    def load(self, table: str, frame: pd.DataFrame) -> LoadStats:
        if table not in UPSERT_SQL:
            raise ValueError(f"unsupported_table={table}")
        if frame.empty:
            return LoadStats()

        id_column = ID_COLUMNS[table]
        ids = [int(value) for value in frame[id_column].tolist()]
        existing = self._existing_ids(table, id_column, ids)
        if table == "ventes":
            inserted = sum(value not in existing for value in ids)
            ignored = len(ids) - inserted
            updated = 0
        else:
            incoming_updates = {
                int(row[id_column]): row["updated_at"] for _, row in frame.iterrows()
            }
            inserted = sum(value not in existing for value in ids)
            updated = sum(
                value in existing and incoming_updates[value] > existing[value] for value in ids
            )
            ignored = len(ids) - inserted - updated

        rows = [tuple(_python_value(value) for value in row) for row in frame.itertuples(index=False, name=None)]
        with self.connection.cursor() as cursor:
            cursor.executemany(UPSERT_SQL[table], rows)
        return LoadStats(inserted=inserted, updated=updated, ignored=ignored)

    def _existing_ids(
        self, table: str, id_column: str, ids: Iterable[int]
    ) -> dict[int, object]:
        id_list = list(ids)
        if not id_list:
            return {}
        selected = id_column if table == "ventes" else f"{id_column}, updated_at"
        query = f"SELECT {selected} FROM oltp.{table} WHERE {id_column} = ANY(%s)"
        with self.connection.cursor() as cursor:
            cursor.execute(query, (id_list,))
            if table == "ventes":
                return {row[0]: True for row in cursor.fetchall()}
            return {row[0]: row[1] for row in cursor.fetchall()}


def _python_value(value: object) -> object:
    if value is pd.NA or (not isinstance(value, (str, bytes)) and pd.isna(value)):
        return None
    if hasattr(value, "item") and not isinstance(value, Decimal):
        try:
            return value.item()
        except ValueError:
            return value
    return value

