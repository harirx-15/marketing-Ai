from __future__ import annotations

import json
from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.lead_intelligence.lead_engine import draft_lead_follow_up_message, score_and_analyze_leads
from app.models.models import Dataset, DatasetColumn, LeadRecord, TaskItem
from app.schemas.schemas import LeadMessageDraftRequest, LeadScoreRequest
from app.services.file_parser import load_dataset_dataframe

router = APIRouter(prefix="/api/leads", tags=["Lead Intelligence"])


class LeadUpdateRequest(BaseModel):
    priority: str | None = None
    rescue_status: str | None = None  # pending, contacted, converted, not_interested, excluded
    notes: str | None = None


class LeadTaskCreateRequest(BaseModel):
    title: str | None = None
    priority: str | None = None
    due_note: str = ""


@router.post("/analyze")
def analyze_leads(payload: LeadScoreRequest, db: Session = Depends(get_db)) -> dict:
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == ds.id).all()
    df = load_dataset_dataframe(ds.stored_path, ds.cleaned_path, ds.file_format, use_cleaned=True)

    result = score_and_analyze_leads(
        df=df,
        columns=cols,
        category=ds.confirmed_category,
        hot_threshold=payload.hot_threshold,
        warm_threshold=payload.warm_threshold,
    )

    if result["applicable"]:
        # Preserve existing user edits (priority, rescue_status, notes) across re-analysis
        existing_by_ext = {
            r.external_lead_id: r
            for r in db.query(LeadRecord).filter(LeadRecord.dataset_id == ds.id).all()
        }
        seen_ext: set[str] = set()
        stored_leads: list[tuple[LeadRecord, dict[str, Any]]] = []

        for l in result["leads"][:500]:
            ext_id = l["external_lead_id"]
            seen_ext.add(ext_id)
            rec = existing_by_ext.get(ext_id)
            if rec:
                rec.lead_name = l["lead_name"]
                rec.email = l["email"]
                rec.phone = l["phone"]
                rec.company_name = l["company_name"]
                rec.last_interaction = l["last_interaction"]
                rec.source = l["source"]
                rec.status = l["status"]
                rec.industry = l["industry"]
                rec.location = l["location"]
                rec.budget = l["budget"]
                rec.interest = l["interest"]
                rec.score = l["score"]
                rec.tier = l["tier"]
                rec.recommended_action = l["recommended_action"]
                rec.conversion_probability = l["conversion_probability"]
                rec.scoring_method = l["scoring_method"]
                rec.score_reasons_json = json.dumps(l["score_reasons"])
                rec.follow_up_date = l["follow_up_date"]
                rec.is_overdue = l["is_overdue"]
                rec.rescue_flag = l["rescue_flag"] and rec.rescue_status not in ("converted", "not_interested", "excluded")
                rec.rescue_reason = l["rescue_reason"]
                l["priority"] = rec.priority
                l["rescue_status"] = rec.rescue_status
                l["notes"] = rec.notes
            else:
                rec = LeadRecord(
                    workspace_id=ds.workspace_id,
                    dataset_id=ds.id,
                    external_lead_id=ext_id,
                    lead_name=l["lead_name"],
                    email=l["email"],
                    phone=l["phone"],
                    company_name=l["company_name"],
                    last_interaction=l["last_interaction"],
                    priority=l["priority"],
                    rescue_status=l["rescue_status"],
                    recommended_action=l["recommended_action"],
                    notes=l["notes"],
                    source=l["source"],
                    status=l["status"],
                    industry=l["industry"],
                    location=l["location"],
                    budget=l["budget"],
                    interest=l["interest"],
                    score=l["score"],
                    tier=l["tier"],
                    conversion_probability=l["conversion_probability"],
                    scoring_method=l["scoring_method"],
                    score_reasons_json=json.dumps(l["score_reasons"]),
                    follow_up_date=l["follow_up_date"],
                    is_overdue=l["is_overdue"],
                    rescue_flag=l["rescue_flag"],
                    rescue_reason=l["rescue_reason"],
                )
                db.add(rec)
            stored_leads.append((rec, l))

        db.commit()
        for rec, l in stored_leads:
            l["id"] = rec.id
            l["rescue_flag"] = rec.rescue_flag

        # Rebuild rescue_opportunities reflecting persisted rescue_status exclusions
        result["rescue_opportunities"] = [l for l in result["leads"] if l.get("rescue_flag")]
        result["summary"]["rescue_candidates"] = len(result["rescue_opportunities"])

    return result


@router.patch("/{lead_id}")
def update_lead_rescue_state(
    lead_id: int, payload: LeadUpdateRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    rec = db.query(LeadRecord).filter(LeadRecord.id == lead_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Lead record not found.")

    if payload.priority is not None:
        if payload.priority not in ("high", "medium", "low"):
            raise HTTPException(status_code=400, detail="Priority must be high, medium, or low.")
        rec.priority = payload.priority

    if payload.rescue_status is not None:
        allowed = {"pending", "contacted", "converted", "not_interested", "excluded"}
        if payload.rescue_status not in allowed:
            raise HTTPException(status_code=400, detail=f"Invalid rescue_status. Allowed: {', '.join(sorted(allowed))}")
        rec.rescue_status = payload.rescue_status
        if payload.rescue_status in ("converted", "not_interested", "excluded"):
            rec.rescue_flag = False
            if payload.rescue_status == "converted":
                rec.status = "Converted"
        elif payload.rescue_status in ("pending", "contacted") and rec.rescue_reason:
            rec.rescue_flag = True

    if payload.notes is not None:
        rec.notes = payload.notes

    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "priority": rec.priority,
        "rescue_status": rec.rescue_status,
        "rescue_flag": rec.rescue_flag,
        "notes": rec.notes,
    }


@router.post("/{lead_id}/create-task")
def create_lead_followup_task(
    lead_id: int, payload: LeadTaskCreateRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    rec = db.query(LeadRecord).filter(LeadRecord.id == lead_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Lead record not found.")

    title = payload.title or f"Follow up with {rec.lead_name} ({rec.tier} lead)"
    prio = payload.priority or rec.priority or "high"
    desc = (
        f"Source: {rec.source} | Stage: {rec.status} | Score: {rec.score} | "
        f"Reason: {rec.rescue_reason or 'Lead Rescue follow-up'}. "
        + (f"Note: {payload.due_note}" if payload.due_note else "")
    )
    task = TaskItem(
        workspace_id=rec.workspace_id,
        title=title,
        description=desc,
        priority=prio,
        status="open",
        action_type="lead_follow_up",
        draft_content="",
        target_ref=rec.email or rec.phone or rec.external_lead_id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return {"task_id": task.id, "title": task.title, "priority": task.priority, "status": task.status}


@router.post("/draft-message")
def generate_lead_draft(payload: LeadMessageDraftRequest, db: Session = Depends(get_db)) -> dict:
    rec = db.query(LeadRecord).filter(LeadRecord.id == payload.lead_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Lead record not found. Run Lead Analysis first.")
    lead_dict = {
        "lead_name": rec.lead_name,
        "company_name": rec.company_name,
        "interest": rec.interest,
        "status": rec.status,
        "last_interaction": rec.last_interaction,
        "rescue_reason": rec.rescue_reason,
    }
    return draft_lead_follow_up_message(lead_dict, channel=payload.channel, tone=payload.tone)
