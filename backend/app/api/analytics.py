from __future__ import annotations

import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.analytics.insight_engine import generate_evidence_insights
from app.analytics.kpi_engine import compute_universal_analytics
from app.database.session import get_db
from app.models.models import AnalysisResult, Dataset, DatasetColumn, Workspace
from app.schemas.schemas import AnalyticsRequest
from app.services.file_parser import load_dataset_dataframe

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.post("/{dataset_id}")
def run_dataset_analytics(
    dataset_id: int,
    payload: AnalyticsRequest,
    db: Session = Depends(get_db),
) -> dict:
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    ws = db.query(Workspace).filter(Workspace.id == ds.workspace_id).first()
    cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == ds.id).all()

    df = load_dataset_dataframe(ds.stored_path, ds.cleaned_path, ds.file_format, use_cleaned=payload.use_cleaned)
    analytics = compute_universal_analytics(
        df=df,
        columns=cols,
        category=ds.confirmed_category,
        currency=ws.currency if ws else "INR",
        date_from=payload.date_from,
        date_to=payload.date_to,
        filters=payload.filters,
    )
    insights = generate_evidence_insights(analytics)
    analytics["insights"] = insights
    analytics["dataset_name"] = ds.name
    analytics["dataset_id"] = ds.id

    # Persist latest analysis summary for reporting & AI context
    db.add(
        AnalysisResult(
            workspace_id=ds.workspace_id,
            dataset_id=ds.id,
            analysis_type="full",
            filters_json=json.dumps(payload.model_dump()),
            kpis_json=json.dumps(analytics["kpis"]),
            insights_json=json.dumps(insights),
            charts_json=json.dumps(
                {
                    "trends_count": len(analytics["trends"]),
                    "campaigns_count": len(analytics["campaign_comparison"]),
                    "channels_count": len(analytics["channel_comparison"]),
                }
            ),
        )
    )
    if ds.status in ("uploaded", "mapped", "cleaned"):
        ds.status = "analyzed"
    db.commit()
    return analytics
