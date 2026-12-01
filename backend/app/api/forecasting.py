from __future__ import annotations

import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.models import Dataset, DatasetColumn, ForecastMetric, ForecastRun
from app.schemas.schemas import ForecastRequest
from app.services.file_parser import load_dataset_dataframe
from app.forecasting.forecast_engine import inspect_forecast_eligibility, run_forecast

router = APIRouter(prefix="/api/forecasting", tags=["Forecasting"])


@router.get("/{dataset_id}/eligibility")
def check_forecast_eligibility(dataset_id: int, db: Session = Depends(get_db)) -> dict:
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == ds.id).all()
    df = load_dataset_dataframe(ds.stored_path, ds.cleaned_path, ds.file_format, use_cleaned=True)
    return inspect_forecast_eligibility(df, cols)


@router.get("/{dataset_id}/history")
def list_forecast_history(dataset_id: int, db: Session = Depends(get_db)) -> list[dict]:
    runs = (
        db.query(ForecastRun)
        .filter(ForecastRun.dataset_id == dataset_id)
        .order_by(ForecastRun.created_at.desc())
        .limit(15)
        .all()
    )
    out = []
    for r in runs:
        out.append(
            {
                "id": r.id,
                "target_metric": r.target_metric,
                "date_column": r.date_column,
                "frequency": r.frequency,
                "horizon_days": r.horizon_days,
                "best_model": r.best_model,
                "status": r.status,
                "eligibility_notes": r.eligibility_notes,
                "explanation": r.explanation,
                "recommendations": json.loads(r.recommendations_json or "[]"),
                "forecast_points": json.loads(r.forecast_points_json or "[]"),
                "model_comparisons": [
                    {
                        "model_name": m.model_name,
                        "mae": m.mae,
                        "rmse": m.rmse,
                        "mape": m.mape,
                        "is_best": m.is_best,
                        "notes": m.notes,
                    }
                    for m in r.metrics
                ],
                "created_at": r.created_at.isoformat(),
            }
        )
    return out


@router.post("/run")
def execute_forecast(payload: ForecastRequest, db: Session = Depends(get_db)) -> dict:
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == ds.id).all()
    df = load_dataset_dataframe(ds.stored_path, ds.cleaned_path, ds.file_format, use_cleaned=True)

    date_col = payload.date_column
    if not date_col:
        date_cols = [c.column_name for c in cols if c.inferred_role == "date"]
        if not date_cols:
            raise HTTPException(
                status_code=400,
                detail="Time-series forecasting is unavailable because no date column was detected in this dataset.",
            )
        date_col = date_cols[0]

    try:
        result = run_forecast(
            df=df,
            date_column=date_col,
            target_column=payload.target_metric,
            horizon_days=payload.horizon_days,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    run = ForecastRun(
        workspace_id=ds.workspace_id,
        dataset_id=ds.id,
        target_metric=payload.target_metric,
        date_column=date_col,
        frequency=result["frequency"],
        horizon_days=payload.horizon_days,
        best_model=result["best_model"],
        status=result["status"],
        eligibility_notes=result["eligibility_notes"],
        explanation=result["explanation"],
        recommendations_json=json.dumps(result["recommendations"]),
        forecast_points_json=json.dumps(result["forecast_points"]),
    )
    db.add(run)
    db.flush()

    for m in result["model_comparisons"]:
        db.add(
            ForecastMetric(
                forecast_run_id=run.id,
                model_name=m["model_name"],
                mae=m["mae"],
                rmse=m["rmse"],
                mape=m["mape"],
                is_best=m["is_best"],
                notes=m["notes"],
            )
        )
    db.commit()
    result["id"] = run.id
    result["target_metric"] = payload.target_metric
    result["date_column"] = date_col
    result["horizon_days"] = payload.horizon_days
    return result
