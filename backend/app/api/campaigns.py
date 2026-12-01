from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.analytics.kpi_engine import compute_universal_analytics
from app.database.session import get_db
from app.models.models import Dataset, DatasetColumn, TaskItem, Workspace
from app.services.file_parser import load_dataset_dataframe

router = APIRouter(prefix="/api/campaigns", tags=["Campaign Intelligence"])


class CampaignTaskCreate(BaseModel):
    workspace_id: int
    title: str
    description: str = ""
    priority: str = "high"


@router.post("/create-task")
def create_campaign_optimization_task(payload: CampaignTaskCreate, db: Session = Depends(get_db)) -> dict:
    ws = db.query(Workspace).filter(Workspace.id == payload.workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    task = TaskItem(
        workspace_id=payload.workspace_id,
        title=payload.title.strip()[:200],
        description=payload.description.strip(),
        priority=payload.priority,
        status="open",
        action_type="campaign_optimization",
        draft_content="",
        target_ref="campaign_intelligence",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return {"task_id": task.id, "title": task.title, "priority": task.priority, "status": task.status}


@router.get("/{dataset_id}")
def analyze_campaigns(dataset_id: int, db: Session = Depends(get_db)) -> dict:
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    ws = db.query(Workspace).filter(Workspace.id == ds.workspace_id).first()
    cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == ds.id).all()
    df = load_dataset_dataframe(ds.stored_path, ds.cleaned_path, ds.file_format, use_cleaned=True)

    analytics = compute_universal_analytics(df, cols, ds.confirmed_category, ws.currency if ws else "INR")
    campaigns = analytics["campaign_comparison"]
    channels = analytics["channel_comparison"]

    if not campaigns and not channels:
        return {
            "applicable": False,
            "reason": "No campaign or channel column is mapped in this dataset. Map a campaign/channel column in Universal Data Lab to enable Campaign Intelligence.",
            "campaigns": [],
            "channels": [],
            "top_performers": [],
            "underperformers": [],
            "recommendations": [],
        }

    total_spend = sum(c.get("spend", 0) for c in campaigns)
    for c in campaigns:
        c["budget_share_pct"] = round(c["spend"] / total_spend * 100.0, 1) if total_spend > 0 and "spend" in c else None

    top_performers = sorted(
        campaigns,
        key=lambda c: c.get("roas", c.get("conversions", c.get("revenue", c.get("records", 0)))),
        reverse=True,
    )[:5]

    underperformers = [
        c
        for c in campaigns
        if (c.get("spend", 0) > 0 and c.get("roas", 99) < 1.2)
        or (c.get("spend", 0) > 0 and c.get("conversions", 1) == 0)
    ]

    recs: list[str] = []
    if underperformers:
        names = ", ".join(u["name"] for u in underperformers[:3])
        recs.append(f"Review high-spend / low-return campaigns ({names}) for audience fatigue, keyword waste, or landing-page friction.")
    if top_performers and "roas" in top_performers[0]:
        recs.append(f"Evaluate incremental budget headroom on top performer '{top_performers[0]['name']}' ({top_performers[0]['roas']}x ROAS).")
    if channels and len(channels) > 1:
        recs.append(f"Compare channel CPA across {', '.join(ch['name'] for ch in channels[:4])} before reallocating media budgets.")
    recs.append("Note: MarketingFlow AI provides evidence-backed budget recommendations; ad platform budgets are never modified automatically.")

    return {
        "applicable": True,
        "currency": ws.currency if ws else "INR",
        "campaigns": campaigns,
        "channels": channels,
        "top_performers": top_performers,
        "underperformers": underperformers,
        "trends": analytics["trends"],
        "recommendations": recs,
    }
