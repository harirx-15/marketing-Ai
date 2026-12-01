from __future__ import annotations

import csv
import io
import json
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.models import CustomerSegment, Dataset, DatasetColumn
from app.schemas.schemas import SegmentationRequest
from app.segmentation.segmentation_engine import detect_segmentation_options, run_segmentation
from app.services.file_parser import load_dataset_dataframe

router = APIRouter(prefix="/api/segmentation", tags=["Segmentation"])


@router.get("/{dataset_id}/options")
def get_segmentation_options(dataset_id: int, db: Session = Depends(get_db)) -> dict:
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == ds.id).all()
    df = load_dataset_dataframe(ds.stored_path, ds.cleaned_path, ds.file_format, use_cleaned=True)
    return detect_segmentation_options(df, cols)


@router.post("/run")
def execute_segmentation(payload: SegmentationRequest, db: Session = Depends(get_db)) -> dict:
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == ds.id).all()
    df = load_dataset_dataframe(ds.stored_path, ds.cleaned_path, ds.file_format, use_cleaned=True)

    result = run_segmentation(df, cols, method=payload.method, n_clusters=payload.n_clusters)

    # Replace previous segments for this dataset
    db.query(CustomerSegment).filter(CustomerSegment.dataset_id == ds.id).delete()
    for seg in result["segments"]:
        db.add(
            CustomerSegment(
                workspace_id=ds.workspace_id,
                dataset_id=ds.id,
                method=result["method"],
                segment_name=seg["segment_name"],
                segment_size=seg["segment_size"],
                pct_of_total=seg["pct_of_total"],
                characteristics_json=json.dumps(seg["characteristics"]),
                interpretation=seg["interpretation"],
                recommended_actions_json=json.dumps(seg["recommended_actions"]),
            )
        )
    db.commit()
    return result


@router.get("/{dataset_id}/export")
def export_segments_csv(
    dataset_id: int,
    method: str = "auto",
    n_clusters: int = 4,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == ds.id).all()
    df = load_dataset_dataframe(ds.stored_path, ds.cleaned_path, ds.file_format, use_cleaned=True)
    result = run_segmentation(df, cols, method=method, n_clusters=n_clusters)
    records = result.get("labeled_records", [])

    output = io.StringIO()
    if records:
        writer = csv.DictWriter(output, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)
    else:
        output.write("message\nNo segment records available\n")

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="segments_dataset_{dataset_id}.csv"'},
    )
