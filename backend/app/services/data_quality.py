from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd


def generate_data_quality_report(
    df: pd.DataFrame, column_profiles: list[dict[str, Any]]
) -> dict[str, Any]:
    total_rows = int(len(df))
    total_columns = int(len(df.columns))
    total_cells = max(total_rows * total_columns, 1)
    missing_cells = int(df.isna().sum().sum())
    duplicate_rows = int(df.duplicated().sum())
    completeness_pct = round(100.0 * (1.0 - (missing_cells / total_cells)), 2)

    dtype_distribution: dict[str, int] = {}
    for prof in column_profiles:
        role = prof["inferred_role"]
        dtype_distribution[role] = dtype_distribution.get(role, 0) + 1

    # Invalid dates check across date columns
    invalid_dates_count = 0
    inconsistent_formats: list[dict[str, Any]] = []
    for prof in column_profiles:
        col = prof["column_name"]
        if prof["inferred_role"] == "date":
            non_null = df[col].dropna()
            parsed = pd.to_datetime(non_null, errors="coerce", format="mixed")
            bad = int(parsed.isna().sum())
            invalid_dates_count += bad
            if bad > 0:
                inconsistent_formats.append(
                    {
                        "column": col,
                        "issue": f"{bad} unparseable date value(s)",
                    }
                )
        elif prof["inferred_role"] == "numeric" and prof["original_dtype"] == "numeric_string":
            inconsistent_formats.append(
                {
                    "column": col,
                    "issue": "Numeric values stored with currency/percent symbols or formatting characters",
                }
            )
        elif prof["inferred_role"] == "categorical":
            s = df[col].dropna().astype(str)
            stripped = s.str.strip()
            if (s != stripped).any():
                inconsistent_formats.append(
                    {
                        "column": col,
                        "issue": "Leading or trailing whitespace detected in category labels",
                    }
                )
            elif s.str.lower().nunique() < s.nunique():
                inconsistent_formats.append(
                    {
                        "column": col,
                        "issue": "Inconsistent letter casing in category values (e.g. 'Google' vs 'google')",
                    }
                )

    # Outlier detection via IQR on numeric columns
    outlier_columns: dict[str, Any] = {}
    for prof in column_profiles:
        col = prof["column_name"]
        if prof["inferred_role"] == "numeric":
            num = _to_numeric_clean(df[col]).dropna()
            if len(num) >= 8:
                q1 = float(num.quantile(0.25))
                q3 = float(num.quantile(0.75))
                iqr = q3 - q1
                if iqr > 0:
                    lower = q1 - 1.5 * iqr
                    upper = q3 + 1.5 * iqr
                    outliers = num[(num < lower) | (num > upper)]
                    if len(outliers) > 0:
                        outlier_columns[col] = {
                            "outlier_count": int(len(outliers)),
                            "lower_bound": round(lower, 2),
                            "upper_bound": round(upper, 2),
                            "min_value": round(float(num.min()), 2),
                            "max_value": round(float(num.max()), 2),
                        }

    warnings: list[str] = []
    if missing_cells > 0:
        warnings.append(f"{missing_cells} missing cell(s) detected ({100 - completeness_pct:.1f}% incomplete).")
    if duplicate_rows > 0:
        warnings.append(f"{duplicate_rows} exact duplicate row(s) found.")
    if invalid_dates_count > 0:
        warnings.append(f"{invalid_dates_count} invalid or unparseable date value(s) detected.")
    if outlier_columns:
        warnings.append(f"Statistical outliers (IQR) detected in {len(outlier_columns)} numeric column(s).")
    if inconsistent_formats:
        warnings.append(f"Format inconsistencies found in {len(inconsistent_formats)} column(s).")
    if total_rows < 14:
        warnings.append("Dataset has fewer than 14 rows; time-series forecasting accuracy may be limited.")

    return {
        "total_rows": total_rows,
        "total_columns": total_columns,
        "missing_cells": missing_cells,
        "duplicate_rows": duplicate_rows,
        "invalid_dates_count": invalid_dates_count,
        "outlier_columns": outlier_columns,
        "dtype_distribution": dtype_distribution,
        "completeness_pct": completeness_pct,
        "warnings": warnings,
        "inconsistent_formats": inconsistent_formats,
    }


def _to_numeric_clean(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")
    cleaned = series.astype(str).str.replace(r"[₹$€£,\s%]", "", regex=True)
    return pd.to_numeric(cleaned, errors="coerce")
