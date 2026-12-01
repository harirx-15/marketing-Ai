from __future__ import annotations

from typing import Any
import pandas as pd

from app.schemas.schemas import CleaningActionRequest
from app.services.data_quality import _to_numeric_clean


def clean_dataframe(
    df: pd.DataFrame,
    column_profiles: list[dict[str, Any]],
    request: CleaningActionRequest,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Apply safe, reversible cleaning operations onto a copy of the dataframe."""
    cleaned = df.copy()
    logs: list[dict[str, Any]] = []

    if request.trim_whitespace:
        affected = 0
        for prof in column_profiles:
            col = prof["column_name"]
            if col in cleaned.columns and prof["inferred_role"] in ("categorical", "text", "identifier"):
                before = cleaned[col].astype(str)
                mask = cleaned[col].notna()
                cleaned.loc[mask, col] = cleaned.loc[mask, col].astype(str).str.strip()
                after = cleaned[col].astype(str)
                affected += int((before != after).sum())
        logs.append(
            {
                "operation_type": "trim_whitespace",
                "rows_affected": affected,
                "summary": f"Trimmed leading/trailing whitespace across text/category cells ({affected} cell(s) updated).",
            }
        )

    # Normalize formatted numeric strings (e.g. "$1,200" -> 1200.0)
    num_converted = 0
    for prof in column_profiles:
        col = prof["column_name"]
        if col in cleaned.columns and prof["inferred_role"] == "numeric" and not pd.api.types.is_numeric_dtype(cleaned[col]):
            cleaned[col] = _to_numeric_clean(cleaned[col])
            num_converted += 1
    if num_converted > 0:
        logs.append(
            {
                "operation_type": "normalize_numeric_strings",
                "rows_affected": num_converted,
                "summary": f"Converted {num_converted} formatted numeric column(s) to standard numbers.",
            }
        )

    if request.standardize_dates:
        date_cols_cleaned = 0
        for prof in column_profiles:
            col = prof["column_name"]
            if col in cleaned.columns and prof["inferred_role"] == "date":
                parsed = pd.to_datetime(cleaned[col], errors="coerce", format="mixed")
                cleaned[col] = parsed.dt.strftime("%Y-%m-%d").where(parsed.notna(), None)
                date_cols_cleaned += 1
        if date_cols_cleaned > 0:
            logs.append(
                {
                    "operation_type": "standardize_dates",
                    "rows_affected": date_cols_cleaned,
                    "summary": f"Standardized {date_cols_cleaned} date column(s) to ISO YYYY-MM-DD format.",
                }
            )

    if request.remove_duplicates:
        before_rows = len(cleaned)
        cleaned = cleaned.drop_duplicates().reset_index(drop=True)
        removed = before_rows - len(cleaned)
        logs.append(
            {
                "operation_type": "remove_duplicates",
                "rows_affected": removed,
                "summary": f"Removed {removed} exact duplicate row(s).",
            }
        )

    # Missing value handling
    if request.numeric_fill_strategy == "drop":
        before_rows = len(cleaned)
        cleaned = cleaned.dropna().reset_index(drop=True)
        dropped = before_rows - len(cleaned)
        logs.append(
            {
                "operation_type": "drop_missing_rows",
                "rows_affected": dropped,
                "summary": f"Dropped {dropped} row(s) containing missing values.",
            }
        )
    else:
        filled_cells = 0
        for prof in column_profiles:
            col = prof["column_name"]
            if col not in cleaned.columns:
                continue
            nulls = int(cleaned[col].isna().sum())
            if nulls == 0:
                continue
            if prof["inferred_role"] == "numeric":
                num_series = pd.to_numeric(cleaned[col], errors="coerce")
                fill_val = 0.0 if request.numeric_fill_strategy == "zero" else float(num_series.median() if not num_series.dropna().empty else 0.0)
                cleaned[col] = num_series.fillna(fill_val)
                filled_cells += nulls
            elif prof["inferred_role"] == "categorical":
                cleaned[col] = cleaned[col].fillna(request.categorical_fill_value)
                filled_cells += nulls
        logs.append(
            {
                "operation_type": f"impute_missing_{request.numeric_fill_strategy}",
                "rows_affected": filled_cells,
                "summary": f"Filled {filled_cells} missing cell(s) (numeric='{request.numeric_fill_strategy}', categorical='{request.categorical_fill_value}').",
            }
        )

    return cleaned, logs
