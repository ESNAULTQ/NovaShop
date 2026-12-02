from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pandas as pd

from etl.transform import (
    CLIENT_COLUMNS,
    PRODUCT_COLUMNS,
    SALE_COLUMNS,
    read_csv,
    transform_clients,
    transform_products,
    transform_sales,
)


TREATMENT_TIME = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)


def test_lot1_clients_are_deduplicated_and_normalized() -> None:
    source = read_csv(str(Path("/app/lot1/clients.csv")))

    result = transform_clients(source, TREATMENT_TIME)

    assert result.lines_read == 502
    assert result.duplicates_removed == 2
    assert len(result.valid) == 500
    assert result.rejects.empty
    assert result.valid["client_id"].is_unique
    assert result.valid["nom"].eq(result.valid["nom"].str.upper()).all()
    assert result.valid["telephone"].isna().sum() == 10
    assert result.valid["code_postal"].str.fullmatch(r"[0-9]{5}").all()
    assert result.valid["code_postal"].str.startswith("0").sum() > 0


def test_clients_invalid_values_are_rejected_with_source_values() -> None:
    frame = pd.DataFrame(
        [
            {
                "client_id": "1",
                "nom": "  dupond ",
                "prenom": " aLICE ",
                "email": "ALICE@EXAMPLE.COM",
                "telephone": "",
                "adresse": " 1 rue de Paris ",
                "ville": " Nice ",
                "code_postal": "06000",
                "date_naissance": "1990-01-01",
                "updated_at": "2024-01-01 10:00:00",
            },
            {
                "client_id": "2",
                "nom": "Martin",
                "prenom": "Bob",
                "email": "not-an-email",
                "telephone": "",
                "adresse": "2 rue A",
                "ville": "Lyon",
                "code_postal": "6900",
                "date_naissance": "not-a-date",
                "updated_at": "2024-01-01 10:00:00",
            },
        ],
        columns=CLIENT_COLUMNS,
    )

    result = transform_clients(frame, TREATMENT_TIME)

    assert len(result.valid) == 1
    assert result.valid.iloc[0]["nom"] == "DUPOND"
    assert result.valid.iloc[0]["prenom"] == "Alice"
    assert result.valid.iloc[0]["email"] == "alice@example.com"
    assert result.valid.iloc[0]["code_postal"] == "06000"
    assert result.valid.iloc[0]["telephone"] is None
    assert len(result.rejects) == 1
    assert result.rejects.iloc[0]["email"] == "not-an-email"
    assert set(result.rejects.iloc[0]["motif"].split(";")) == {
        "invalid_birth_date",
        "invalid_email",
        "invalid_postal_code",
    }


def test_products_reject_invalid_price_and_unknown_category() -> None:
    frame = pd.DataFrame(
        [
            {
                "produit_id": "1",
                "libelle": "Produit valide",
                "categorie_id": "1",
                "prix": "12.345",
                "updated_at": "2024-01-01 10:00:00",
            },
            {
                "produit_id": "2",
                "libelle": "Prix invalide",
                "categorie_id": "1",
                "prix": "0",
                "updated_at": "2024-01-01 10:00:00",
            },
            {
                "produit_id": "3",
                "libelle": "Catégorie inconnue",
                "categorie_id": "999",
                "prix": "9.99",
                "updated_at": "2024-01-01 10:00:00",
            },
        ],
        columns=PRODUCT_COLUMNS,
    )

    result = transform_products(frame, TREATMENT_TIME, {1})

    assert len(result.valid) == 1
    assert result.valid.iloc[0]["prix"] == Decimal("12.35")
    assert set(result.rejects["motif"]) == {"invalid_price", "unknown_category"}


def test_sales_validate_references_date_quantity_and_amount() -> None:
    frame = pd.DataFrame(
        [
            {
                "vente_id": "1",
                "date_vente": "2026-11-29",
                "client_id": "1",
                "produit_id": "10",
                "quantite": "2",
                "montant": "19.98",
            },
            {
                "vente_id": "2",
                "date_vente": "2026-12-01",
                "client_id": "999",
                "produit_id": "10",
                "quantite": "0",
                "montant": "18.00",
            },
        ],
        columns=SALE_COLUMNS,
    )

    result = transform_sales(frame, TREATMENT_TIME, {1}, {10: Decimal("9.99")})

    assert len(result.valid) == 1
    assert len(result.rejects) == 1
    assert set(result.rejects.iloc[0]["motif"].split(";")) == {
        "invalid_quantity",
        "future_sale_date",
        "unknown_client",
    }

