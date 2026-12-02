from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re
from typing import Iterable, Mapping

import pandas as pd

from etl.models import TransformResult


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
POSTAL_RE = re.compile(r"^[0-9]{5}$")
MONEY_QUANTUM = Decimal("0.01")

CLIENT_COLUMNS = [
    "client_id",
    "nom",
    "prenom",
    "email",
    "telephone",
    "adresse",
    "ville",
    "code_postal",
    "date_naissance",
    "updated_at",
]
CATEGORY_COLUMNS = ["categorie_id", "libelle", "updated_at"]
PRODUCT_COLUMNS = ["produit_id", "libelle", "categorie_id", "prix", "updated_at"]
SALE_COLUMNS = ["vente_id", "date_vente", "client_id", "produit_id", "quantite", "montant"]


def read_csv(path: str) -> pd.DataFrame:
    """Read every source column as text so leading zeroes are preserved."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


def _require_columns(df: pd.DataFrame, expected: list[str]) -> None:
    missing = [column for column in expected if column not in df.columns]
    unexpected = [column for column in df.columns if column not in expected]
    if missing or unexpected:
        raise ValueError(f"invalid_schema missing={missing} unexpected={unexpected}")


def _clean_space(value: object) -> str:
    return " ".join(str(value).strip().split())


def _add_reason(reasons: dict[int, list[str]], mask: pd.Series, code: str) -> None:
    for index in mask[mask].index:
        reasons[index].append(code)


def _parse_positive_integer(series: pd.Series) -> pd.Series:
    parsed = pd.to_numeric(series, errors="coerce")
    valid_integer = parsed.notna() & (parsed % 1 == 0) & (parsed > 0)
    return parsed.where(valid_integer).astype("Int64")


def _parse_money(value: str, *, strictly_positive: bool) -> Decimal | None:
    try:
        parsed = Decimal(value)
        if not parsed.is_finite():
            return None
        if strictly_positive and parsed <= 0:
            return None
        if not strictly_positive and parsed < 0:
            return None
        return parsed.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        return None


def _deduplicate_latest(
    df: pd.DataFrame,
    *,
    id_column: str,
    updated_column: str,
    business_columns: list[str],
) -> tuple[pd.DataFrame, int]:
    """Keep the latest state per ID and expose ambiguous latest rows as rejects."""
    valid_key = df[id_column].notna() & df[updated_column].notna()
    result_indices: list[int] = list(df.index[~valid_key])
    duplicates_removed = 0

    for _, group in df.loc[valid_key].groupby(id_column, sort=False):
        maximum = group[updated_column].max()
        latest = group.loc[group[updated_column] == maximum]
        distinct_latest = latest[business_columns].drop_duplicates()
        if len(latest) > 1 and len(distinct_latest) > 1:
            df.loc[latest.index, "_dedup_conflict"] = True
            result_indices.extend(latest.index.tolist())
            duplicates_removed += len(group) - len(latest)
        else:
            result_indices.append(int(latest.index[-1]))
            duplicates_removed += len(group) - 1

    return df.loc[sorted(result_indices)].copy(), duplicates_removed


def _build_rejects(
    df: pd.DataFrame,
    raw_by_line: Mapping[int, Mapping[str, str]],
    reasons: dict[int, list[str]],
    source_columns: list[str],
) -> pd.DataFrame:
    records: list[dict[str, object]] = []
    for index, codes in reasons.items():
        if not codes:
            continue
        line_number = int(df.loc[index, "_source_line"])
        record: dict[str, object] = {
            "numero_ligne": line_number,
            "motif": ";".join(dict.fromkeys(codes)),
        }
        record.update({column: raw_by_line[line_number][column] for column in source_columns})
        records.append(record)
    return pd.DataFrame(records, columns=["numero_ligne", "motif", *source_columns])


def _raw_rows(df: pd.DataFrame, columns: list[str]) -> dict[int, dict[str, str]]:
    return {
        row_number: {column: str(row[column]) for column in columns}
        for row_number, (_, row) in enumerate(df.iterrows(), start=2)
    }


def transform_clients(df: pd.DataFrame, treatment_time: datetime) -> TransformResult:
    _require_columns(df, CLIENT_COLUMNS)
    lines_read = len(df)
    raw_by_line = _raw_rows(df, CLIENT_COLUMNS)
    work = df.copy()
    work["_source_line"] = range(2, len(work) + 2)

    for column in CLIENT_COLUMNS:
        work[column] = work[column].map(_clean_space)
    work["nom"] = work["nom"].str.upper()
    work["prenom"] = work["prenom"].str.lower().str.capitalize()
    work["email"] = work["email"].str.lower()
    work["telephone"] = work["telephone"].replace("", None)
    work["_client_id"] = _parse_positive_integer(work["client_id"])
    work["_updated_at"] = pd.to_datetime(
        work["updated_at"], format="%Y-%m-%d %H:%M:%S", errors="coerce"
    )
    work["_date_naissance"] = pd.to_datetime(
        work["date_naissance"], format="%Y-%m-%d", errors="coerce"
    )
    work["_dedup_conflict"] = False

    work, duplicates_removed = _deduplicate_latest(
        work,
        id_column="_client_id",
        updated_column="_updated_at",
        business_columns=[column for column in CLIENT_COLUMNS if column != "updated_at"],
    )
    reasons = {index: [] for index in work.index}
    _add_reason(reasons, work["_client_id"].isna(), "invalid_client_id")
    _add_reason(reasons, work["_updated_at"].isna(), "invalid_updated_at")
    _add_reason(reasons, work["_date_naissance"].isna(), "invalid_birth_date")
    _add_reason(reasons, work["_dedup_conflict"], "duplicate_same_timestamp_conflict")
    _add_reason(reasons, ~work["email"].map(lambda value: bool(EMAIL_RE.fullmatch(value))), "invalid_email")
    _add_reason(reasons, ~work["code_postal"].map(lambda value: bool(POSTAL_RE.fullmatch(value))), "invalid_postal_code")
    for column in ["nom", "prenom", "adresse", "ville"]:
        _add_reason(reasons, work[column].eq(""), f"missing_{column}")

    rejects = _build_rejects(work, raw_by_line, reasons, CLIENT_COLUMNS)
    valid_indices = [index for index, codes in reasons.items() if not codes]
    valid = work.loc[valid_indices].copy()
    output = pd.DataFrame(
        {
            "client_id": valid["_client_id"].astype("int64"),
            "nom": valid["nom"],
            "prenom": valid["prenom"],
            "email": valid["email"],
            "telephone": valid["telephone"],
            "adresse": valid["adresse"],
            "ville": valid["ville"],
            "code_postal": valid["code_postal"],
            "date_naissance": valid["_date_naissance"].dt.date,
            "updated_at": valid["_updated_at"].map(lambda value: value.to_pydatetime()),
            "date_traitement": treatment_time,
        }
    )
    return TransformResult(output.reset_index(drop=True), rejects, lines_read, duplicates_removed)


def transform_categories(df: pd.DataFrame, treatment_time: datetime) -> TransformResult:
    _require_columns(df, CATEGORY_COLUMNS)
    lines_read = len(df)
    raw_by_line = _raw_rows(df, CATEGORY_COLUMNS)
    work = df.copy()
    work["_source_line"] = range(2, len(work) + 2)
    for column in CATEGORY_COLUMNS:
        work[column] = work[column].map(_clean_space)
    work["_categorie_id"] = _parse_positive_integer(work["categorie_id"])
    work["_updated_at"] = pd.to_datetime(
        work["updated_at"], format="%Y-%m-%d %H:%M:%S", errors="coerce"
    )
    work["_dedup_conflict"] = False
    work, duplicates_removed = _deduplicate_latest(
        work,
        id_column="_categorie_id",
        updated_column="_updated_at",
        business_columns=["categorie_id", "libelle"],
    )
    reasons = {index: [] for index in work.index}
    _add_reason(reasons, work["_categorie_id"].isna(), "invalid_category_id")
    _add_reason(reasons, work["_updated_at"].isna(), "invalid_updated_at")
    _add_reason(reasons, work["libelle"].eq(""), "missing_label")
    _add_reason(reasons, work["_dedup_conflict"], "duplicate_same_timestamp_conflict")
    rejects = _build_rejects(work, raw_by_line, reasons, CATEGORY_COLUMNS)
    valid_indices = [index for index, codes in reasons.items() if not codes]
    valid = work.loc[valid_indices]
    output = pd.DataFrame(
        {
            "categorie_id": valid["_categorie_id"].astype("int64"),
            "libelle": valid["libelle"],
            "updated_at": valid["_updated_at"].map(lambda value: value.to_pydatetime()),
            "date_traitement": treatment_time,
        }
    )
    return TransformResult(output.reset_index(drop=True), rejects, lines_read, duplicates_removed)


def transform_products(
    df: pd.DataFrame,
    treatment_time: datetime,
    category_ids: Iterable[int],
) -> TransformResult:
    _require_columns(df, PRODUCT_COLUMNS)
    lines_read = len(df)
    raw_by_line = _raw_rows(df, PRODUCT_COLUMNS)
    known_categories = set(category_ids)
    work = df.copy()
    work["_source_line"] = range(2, len(work) + 2)
    for column in PRODUCT_COLUMNS:
        work[column] = work[column].map(_clean_space)
    work["_produit_id"] = _parse_positive_integer(work["produit_id"])
    work["_categorie_id"] = _parse_positive_integer(work["categorie_id"])
    work["_prix"] = work["prix"].map(lambda value: _parse_money(value, strictly_positive=True))
    work["_updated_at"] = pd.to_datetime(
        work["updated_at"], format="%Y-%m-%d %H:%M:%S", errors="coerce"
    )
    work["_dedup_conflict"] = False
    work, duplicates_removed = _deduplicate_latest(
        work,
        id_column="_produit_id",
        updated_column="_updated_at",
        business_columns=[column for column in PRODUCT_COLUMNS if column != "updated_at"],
    )
    reasons = {index: [] for index in work.index}
    _add_reason(reasons, work["_produit_id"].isna(), "invalid_product_id")
    _add_reason(reasons, work["_categorie_id"].isna(), "invalid_category_id")
    _add_reason(reasons, work["_prix"].isna(), "invalid_price")
    _add_reason(reasons, work["_updated_at"].isna(), "invalid_updated_at")
    _add_reason(reasons, work["libelle"].eq(""), "missing_label")
    _add_reason(
        reasons,
        work["_categorie_id"].notna() & ~work["_categorie_id"].isin(known_categories),
        "unknown_category",
    )
    _add_reason(reasons, work["_dedup_conflict"], "duplicate_same_timestamp_conflict")
    rejects = _build_rejects(work, raw_by_line, reasons, PRODUCT_COLUMNS)
    valid_indices = [index for index, codes in reasons.items() if not codes]
    valid = work.loc[valid_indices]
    output = pd.DataFrame(
        {
            "produit_id": valid["_produit_id"].astype("int64"),
            "libelle": valid["libelle"],
            "categorie_id": valid["_categorie_id"].astype("int64"),
            "prix": valid["_prix"],
            "updated_at": valid["_updated_at"].map(lambda value: value.to_pydatetime()),
            "date_traitement": treatment_time,
        }
    )
    return TransformResult(output.reset_index(drop=True), rejects, lines_read, duplicates_removed)


def transform_sales(
    df: pd.DataFrame,
    treatment_time: datetime,
    client_ids: Iterable[int],
    product_prices: Mapping[int, Decimal],
) -> TransformResult:
    _require_columns(df, SALE_COLUMNS)
    lines_read = len(df)
    raw_by_line = _raw_rows(df, SALE_COLUMNS)
    known_clients = set(client_ids)
    work = df.copy()
    work["_source_line"] = range(2, len(work) + 2)
    for column in SALE_COLUMNS:
        work[column] = work[column].map(_clean_space)
    work["_vente_id"] = _parse_positive_integer(work["vente_id"])
    work["_client_id"] = _parse_positive_integer(work["client_id"])
    work["_produit_id"] = _parse_positive_integer(work["produit_id"])
    work["_quantite"] = _parse_positive_integer(work["quantite"])
    work["_date_vente"] = pd.to_datetime(work["date_vente"], format="%Y-%m-%d", errors="coerce")
    work["_montant"] = work["montant"].map(lambda value: _parse_money(value, strictly_positive=False))

    reasons = {index: [] for index in work.index}
    _add_reason(reasons, work["_vente_id"].isna(), "invalid_sale_id")
    _add_reason(reasons, work["_client_id"].isna(), "invalid_client_id")
    _add_reason(reasons, work["_produit_id"].isna(), "invalid_product_id")
    _add_reason(reasons, work["_quantite"].isna(), "invalid_quantity")
    _add_reason(reasons, work["_date_vente"].isna(), "invalid_sale_date")
    _add_reason(reasons, work["_montant"].isna(), "invalid_amount")
    _add_reason(
        reasons,
        work["_date_vente"].notna() & (work["_date_vente"].dt.date > treatment_time.date()),
        "future_sale_date",
    )
    _add_reason(
        reasons,
        work["_client_id"].notna() & ~work["_client_id"].isin(known_clients),
        "unknown_client",
    )
    _add_reason(
        reasons,
        work["_produit_id"].notna() & ~work["_produit_id"].isin(product_prices),
        "unknown_product",
    )

    for index, row in work.iterrows():
        if row["_produit_id"] is pd.NA or pd.isna(row["_produit_id"]):
            continue
        product_id = int(row["_produit_id"])
        if product_id not in product_prices or pd.isna(row["_quantite"]) or row["_montant"] is None:
            continue
        expected = product_prices[product_id] * int(row["_quantite"])
        if abs(row["_montant"] - expected) > MONEY_QUANTUM:
            reasons[index].append("amount_mismatch")

    duplicate_mask = work["_vente_id"].notna() & work["_vente_id"].duplicated(keep="first")
    _add_reason(reasons, duplicate_mask, "duplicate_sale_id_in_file")
    rejects = _build_rejects(work, raw_by_line, reasons, SALE_COLUMNS)
    valid_indices = [index for index, codes in reasons.items() if not codes]
    valid = work.loc[valid_indices]
    output = pd.DataFrame(
        {
            "vente_id": valid["_vente_id"].astype("int64"),
            "date_vente": valid["_date_vente"].dt.date,
            "client_id": valid["_client_id"].astype("int64"),
            "produit_id": valid["_produit_id"].astype("int64"),
            "quantite": valid["_quantite"].astype("int64"),
            "montant": valid["_montant"],
            "date_traitement": treatment_time,
        }
    )
    return TransformResult(output.reset_index(drop=True), rejects, lines_read)

