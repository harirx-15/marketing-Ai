from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd
from fastapi import HTTPException, status


def parse_tabular_file(file_path: Path, file_format: str) -> pd.DataFrame:
    """Safely parse CSV, XLSX, XLS, or JSON files into a Pandas DataFrame."""
    ext = file_format.lower().lstrip(".")
    try:
        if ext == "csv":
            df = _read_csv_with_fallback(file_path)
        elif ext == "xlsx":
            df = pd.read_excel(file_path, engine="openpyxl")
        elif ext == "xls":
            df = pd.read_excel(file_path, engine="xlrd")
        elif ext == "json":
            df = _read_json_flexible(file_path)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file format: {file_format}",
            )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse {ext.upper()} file. Ensure it is well-formed and not corrupted. ({type(exc).__name__})",
        ) from exc

    if df.empty or len(df.columns) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded dataset contains no rows or columns.",
        )

    # Clean column names while preserving readability and uniqueness
    cleaned_cols: list[str] = []
    seen: dict[str, int] = {}
    for idx, col in enumerate(df.columns):
        name = str(col).strip()
        if not name or name.startswith("Unnamed:"):
            name = f"column_{idx + 1}"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 0
        cleaned_cols.append(name)
    df.columns = cleaned_cols
    return df


def _read_csv_with_fallback(file_path: Path) -> pd.DataFrame:
    for encoding in ("utf-8", "utf-8-sig", "latin-1", "cp1252"):
        try:
            return pd.read_csv(file_path, encoding=encoding)
        except UnicodeDecodeError:
            continue
    return pd.read_csv(file_path, encoding="utf-8", errors="replace")


def _read_json_flexible(file_path: Path) -> pd.DataFrame:
    raw = json.loads(file_path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return pd.json_normalize(raw)
    if isinstance(raw, dict):
        # Support { "data": [...] } or { "records": [...] } or dict-of-lists
        for key in ("data", "records", "rows", "items", "results"):
            if key in raw and isinstance(raw[key], list):
                return pd.json_normalize(raw[key])
        return pd.DataFrame(raw)
    raise ValueError("JSON root must be an array of records or an object containing records.")


def dataframe_to_preview(df: pd.DataFrame, limit: int = 50) -> list[dict[str, Any]]:
    subset = df.head(limit).copy()
    records: list[dict[str, Any]] = []
    for _, row in subset.iterrows():
        item: dict[str, Any] = {}
        for col in subset.columns:
            val = row[col]
            if pd.isna(val):
                item[col] = None
            elif isinstance(val, (np.integer,)):
                item[col] = int(val)
            elif isinstance(val, (np.floating,)):
                item[col] = None if np.isnan(val) or np.isinf(val) else round(float(val), 4)
            elif isinstance(val, (pd.Timestamp,)):
                item[col] = val.isoformat()
            else:
                item[col] = str(val) if not isinstance(val, (str, int, float, bool)) else val
        records.append(item)
    return records


def load_dataset_dataframe(stored_path: str, cleaned_path: str | None, file_format: str, use_cleaned: bool = True) -> pd.DataFrame:
    target = Path(cleaned_path) if (use_cleaned and cleaned_path and Path(cleaned_path).exists()) else Path(stored_path)
    if target.suffix.lower() == ".parquet":
        return pd.read_parquet(target)
    if target.suffix.lower() == ".csv" and use_cleaned and cleaned_path and Path(cleaned_path).exists():
        return pd.read_csv(target)
    return parse_tabular_file(target, file_format)
