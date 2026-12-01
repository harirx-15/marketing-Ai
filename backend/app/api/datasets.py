from __future__ import annotations

import json
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import generate_safe_filename, resolve_safe_path, validate_upload_extension
from app.database.session import get_db
from app.models.models import (
    CleaningOperation,
    DataQualityReport,
    Dataset,
    DatasetColumn,
    Workspace,
)
from app.schemas.schemas import (
    CleaningActionRequest,
    CleaningOperationOut,
    ColumnMappingUpdate,
    DataQualityReportOut,
    DatasetColumnOut,
    DatasetDetailOut,
    DatasetSummaryOut,
)
from app.services.column_mapper import CANONICAL_METRICS, detect_column_profiles
from app.services.data_cleaner import clean_dataframe
from app.services.data_quality import generate_data_quality_report
from app.services.dataset_classifier import DATASET_CATEGORIES, classify_dataset
from app.services.file_parser import dataframe_to_preview, load_dataset_dataframe, parse_tabular_file

router = APIRouter(prefix="/api/datasets", tags=["Datasets"])


def _dataset_to_summary(ds: Dataset) -> DatasetSummaryOut:
    return DatasetSummaryOut(
        id=ds.id,
        workspace_id=ds.workspace_id,
        name=ds.name,
        original_filename=ds.original_filename,
        file_format=ds.file_format,
        file_size_bytes=ds.file_size_bytes,
        row_count=ds.row_count,
        column_count=ds.column_count,
        detected_category=ds.detected_category,
        confirmed_category=ds.confirmed_category,
        classification_confidence=ds.classification_confidence,
        classification_rationale=ds.classification_rationale,
        is_confirmed=ds.is_confirmed,
        is_demo=ds.is_demo,
        status=ds.status,
        has_cleaned_version=bool(ds.cleaned_path and Path(ds.cleaned_path).exists()),
        created_at=ds.created_at,
        updated_at=ds.updated_at,
    )


def _dataset_to_detail(ds: Dataset, db: Session, use_cleaned: bool = True) -> DatasetDetailOut:
    cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == ds.id).order_by(DatasetColumn.id.asc()).all()
    qr = (
        db.query(DataQualityReport)
        .filter(DataQualityReport.dataset_id == ds.id)
        .order_by(DataQualityReport.created_at.desc())
        .first()
    )
    clean_ops = (
        db.query(CleaningOperation)
        .filter(CleaningOperation.dataset_id == ds.id)
        .order_by(CleaningOperation.created_at.desc())
        .all()
    )
    preview_rows: list[dict] = []
    try:
        df = load_dataset_dataframe(ds.stored_path, ds.cleaned_path, ds.file_format, use_cleaned=use_cleaned)
        preview_rows = dataframe_to_preview(df, limit=50)
    except Exception:
        preview_rows = []

    return DatasetDetailOut(
        **_dataset_to_summary(ds).model_dump(),
        columns=[
            DatasetColumnOut(
                id=c.id,
                column_name=c.column_name,
                original_dtype=c.original_dtype,
                inferred_role=c.inferred_role,
                detected_metric=c.detected_metric,
                mapped_metric=c.mapped_metric,
                mapping_confidence=c.mapping_confidence,
                null_count=c.null_count,
                unique_count=c.unique_count,
                sample_values=json.loads(c.sample_values_json or "[]"),
            )
            for c in cols
        ],
        quality_report=(
            DataQualityReportOut(
                id=qr.id,
                dataset_id=qr.dataset_id,
                total_rows=qr.total_rows,
                total_columns=qr.total_columns,
                missing_cells=qr.missing_cells,
                duplicate_rows=qr.duplicate_rows,
                invalid_dates_count=qr.invalid_dates_count,
                outlier_columns=json.loads(qr.outlier_columns_json or "{}"),
                dtype_distribution=json.loads(qr.dtype_distribution_json or "{}"),
                completeness_pct=qr.completeness_pct,
                warnings=json.loads(qr.warnings_json or "[]"),
                inconsistent_formats=json.loads(qr.inconsistent_formats_json or "[]"),
                created_at=qr.created_at,
            )
            if qr
            else None
        ),
        cleaning_operations=[
            CleaningOperationOut(
                id=op.id,
                operation_type=op.operation_type,
                parameters=json.loads(op.parameters_json or "{}"),
                rows_affected=op.rows_affected,
                summary=op.summary,
                created_at=op.created_at,
            )
            for op in clean_ops
        ],
        preview_rows=preview_rows,
    )


def persist_new_dataset_from_file(
    db: Session,
    workspace_id: int,
    name: str,
    original_filename: str,
    stored_path: Path,
    file_format: str,
    file_size_bytes: int,
    is_demo: bool = False,
) -> Dataset:
    df = parse_tabular_file(stored_path, file_format)
    profiles = detect_column_profiles(df)
    category, confidence, rationale = classify_dataset(profiles)
    quality = generate_data_quality_report(df, profiles)

    ds = Dataset(
        workspace_id=workspace_id,
        name=name,
        original_filename=original_filename,
        stored_path=str(stored_path),
        cleaned_path=None,
        file_format=file_format,
        file_size_bytes=file_size_bytes,
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        detected_category=category,
        confirmed_category=category,
        classification_confidence=confidence,
        classification_rationale=rationale,
        is_confirmed=is_demo,
        is_demo=is_demo,
        status="mapped" if is_demo else "uploaded",
    )
    db.add(ds)
    db.flush()

    for prof in profiles:
        db.add(
            DatasetColumn(
                dataset_id=ds.id,
                column_name=prof["column_name"],
                original_dtype=prof["original_dtype"],
                inferred_role=prof["inferred_role"],
                detected_metric=prof["detected_metric"],
                mapped_metric=prof["mapped_metric"],
                mapping_confidence=prof["mapping_confidence"],
                null_count=prof["null_count"],
                unique_count=prof["unique_count"],
                sample_values_json=json.dumps(prof["sample_values"]),
            )
        )

    db.add(
        DataQualityReport(
            dataset_id=ds.id,
            total_rows=quality["total_rows"],
            total_columns=quality["total_columns"],
            missing_cells=quality["missing_cells"],
            duplicate_rows=quality["duplicate_rows"],
            invalid_dates_count=quality["invalid_dates_count"],
            outlier_columns_json=json.dumps(quality["outlier_columns"]),
            dtype_distribution_json=json.dumps(quality["dtype_distribution"]),
            completeness_pct=quality["completeness_pct"],
            warnings_json=json.dumps(quality["warnings"]),
            inconsistent_formats_json=json.dumps(quality["inconsistent_formats"]),
        )
    )
    db.commit()
    db.refresh(ds)
    return ds


@router.get("/meta/options")
def get_dataset_meta_options() -> dict:
    return {
        "categories": [
            {"key": k, "label": v["label"]} for k, v in DATASET_CATEGORIES.items()
        ],
        "canonical_metrics": CANONICAL_METRICS,
    }


@router.get("", response_model=list[DatasetSummaryOut])
def list_datasets(workspace_id: int, db: Session = Depends(get_db)) -> list[DatasetSummaryOut]:
    datasets = (
        db.query(Dataset)
        .filter(Dataset.workspace_id == workspace_id)
        .order_by(Dataset.created_at.desc())
        .all()
    )
    return [_dataset_to_summary(d) for d in datasets]


@router.post("/upload", response_model=DatasetDetailOut, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    workspace_id: int = Form(...),
    name: str | None = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> DatasetDetailOut:
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")

    settings = get_settings()
    ext = validate_upload_extension(file.filename or "")
    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
        )

    safe_name = generate_safe_filename(file.filename or "dataset" + ext, workspace_id)
    dest_path = resolve_safe_path(settings.uploads_dir, settings.uploads_dir / safe_name)
    dest_path.write_bytes(content)

    try:
        display_name = (name or Path(file.filename or safe_name).stem).strip()[:180]
        ds = persist_new_dataset_from_file(
            db=db,
            workspace_id=workspace_id,
            name=display_name or "Uploaded Dataset",
            original_filename=Path(file.filename or safe_name).name,
            stored_path=dest_path,
            file_format=ext.lstrip("."),
            file_size_bytes=len(content),
            is_demo=False,
        )
    except Exception:
        if dest_path.exists():
            dest_path.unlink(missing_ok=True)
        raise

    return _dataset_to_detail(ds, db, use_cleaned=False)


@router.get("/{dataset_id}", response_model=DatasetDetailOut)
def get_dataset_detail(
    dataset_id: int,
    use_cleaned: bool = True,
    db: Session = Depends(get_db),
) -> DatasetDetailOut:
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return _dataset_to_detail(ds, db, use_cleaned=use_cleaned)


@router.put("/{dataset_id}/mapping", response_model=DatasetDetailOut)
def update_column_mapping(
    dataset_id: int,
    payload: ColumnMappingUpdate,
    db: Session = Depends(get_db),
) -> DatasetDetailOut:
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == dataset_id).all()
    col_map = {c.column_name: c for c in cols}
    for col_name, metric in payload.mappings.items():
        if col_name in col_map:
            col_map[col_name].mapped_metric = metric if metric else None
            col_map[col_name].mapping_confidence = 1.0 if metric else 0.0

    if payload.confirmed_category:
        if payload.confirmed_category not in DATASET_CATEGORIES:
            raise HTTPException(status_code=400, detail="Invalid dataset category.")
        ds.confirmed_category = payload.confirmed_category

    if payload.confirm_dataset:
        ds.is_confirmed = True
        ds.status = "mapped"

    db.commit()
    db.refresh(ds)
    return _dataset_to_detail(ds, db)


@router.post("/{dataset_id}/clean", response_model=DatasetDetailOut)
def clean_dataset(
    dataset_id: int,
    payload: CleaningActionRequest,
    db: Session = Depends(get_db),
) -> DatasetDetailOut:
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    settings = get_settings()
    # Always read from original stored_path so original data is never overwritten
    raw_df = parse_tabular_file(Path(ds.stored_path), ds.file_format)
    cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == dataset_id).all()
    profiles = [
        {
            "column_name": c.column_name,
            "original_dtype": c.original_dtype,
            "inferred_role": c.inferred_role,
            "detected_metric": c.detected_metric,
            "mapped_metric": c.mapped_metric,
        }
        for c in cols
    ]

    cleaned_df, op_logs = clean_dataframe(raw_df, profiles, payload)
    if payload.approve_save:
        cleaned_filename = f"cleaned_ws_{ds.workspace_id}_ds_{ds.id}.csv"
        cleaned_path = resolve_safe_path(settings.cleaned_dir, settings.cleaned_dir / cleaned_filename)
        cleaned_df.to_csv(cleaned_path, index=False)
        ds.cleaned_path = str(cleaned_path)
        ds.row_count = int(len(cleaned_df))
        ds.status = "cleaned"

        # Refresh column profile & quality report on cleaned dataframe
        new_profiles = detect_column_profiles(cleaned_df)
        new_quality = generate_data_quality_report(cleaned_df, new_profiles)
        prof_by_name = {p["column_name"]: p for p in new_profiles}
        for c in cols:
            if c.column_name in prof_by_name:
                p = prof_by_name[c.column_name]
                c.null_count = p["null_count"]
                c.unique_count = p["unique_count"]
                c.inferred_role = p["inferred_role"]

        db.add(
            DataQualityReport(
                dataset_id=ds.id,
                total_rows=new_quality["total_rows"],
                total_columns=new_quality["total_columns"],
                missing_cells=new_quality["missing_cells"],
                duplicate_rows=new_quality["duplicate_rows"],
                invalid_dates_count=new_quality["invalid_dates_count"],
                outlier_columns_json=json.dumps(new_quality["outlier_columns"]),
                dtype_distribution_json=json.dumps(new_quality["dtype_distribution"]),
                completeness_pct=new_quality["completeness_pct"],
                warnings_json=json.dumps(new_quality["warnings"]),
                inconsistent_formats_json=json.dumps(new_quality["inconsistent_formats"]),
            )
        )
        for op in op_logs:
            db.add(
                CleaningOperation(
                    dataset_id=ds.id,
                    operation_type=op["operation_type"],
                    parameters_json=json.dumps(payload.model_dump()),
                    rows_affected=op["rows_affected"],
                    summary=op["summary"],
                )
            )
        db.commit()
        db.refresh(ds)

    return _dataset_to_detail(ds, db, use_cleaned=True)


@router.delete("/{dataset_id}", status_code=status.HTTP_200_OK)
def delete_dataset(dataset_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    settings = get_settings()
    for p_str in (ds.stored_path, ds.cleaned_path):
        if p_str:
            try:
                p = resolve_safe_path(settings.storage_dir, Path(p_str))
                if p.exists():
                    p.unlink()
            except Exception:
                pass

    name = ds.name
    db.delete(ds)
    db.commit()
    return {"message": f"Dataset '{name}' and associated files were deleted."}
