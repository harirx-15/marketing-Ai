from __future__ import annotations

import json
from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.ai_manager import ask_module_assistant
from app.database.session import get_db
from app.models.models import AIAnalysisHistory, Dataset, Workspace
from app.schemas.schemas import AIQuestionRequest

router = APIRouter(prefix="/api/ai", tags=["AI Assistant"])


class ModuleAssistantRequest(BaseModel):
    module: str = Field(..., description="analyst, forecasting, campaigns, automation, lead_rescue, communication")
    workspace_id: int
    dataset_id: int | None = None
    question: str = Field(..., min_length=2, max_length=3000)
    history: list[dict[str, str]] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)


@router.get("/{dataset_id}/history")
def get_ai_history(dataset_id: int, db: Session = Depends(get_db)) -> list[dict]:
    rows = (
        db.query(AIAnalysisHistory)
        .filter(AIAnalysisHistory.dataset_id == dataset_id)
        .order_by(AIAnalysisHistory.created_at.desc())
        .limit(30)
        .all()
    )
    return [
        {
            "id": r.id,
            "question": r.question,
            "answer": r.answer,
            "evidence": json.loads(r.evidence_json or "[]"),
            "limitations": json.loads(r.limitations_json or "[]"),
            "recommendations": json.loads(r.recommendations_json or "[]"),
            "provider_used": r.provider_used,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/ask")
def ask_ai_analyst(payload: AIQuestionRequest, db: Session = Depends(get_db)) -> dict:
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    recent_rows = (
        db.query(AIAnalysisHistory)
        .filter(AIAnalysisHistory.dataset_id == ds.id)
        .order_by(AIAnalysisHistory.created_at.desc())
        .limit(3)
        .all()
    )
    history = []
    for r in reversed(recent_rows):
        history.append({"role": "user", "content": r.question})
        history.append({"role": "assistant", "content": r.answer[:400]})

    response = ask_module_assistant(
        db=db,
        module="analyst",
        workspace_id=ds.workspace_id,
        dataset_id=ds.id,
        question=payload.question,
        history=history,
    )

    record = AIAnalysisHistory(
        workspace_id=ds.workspace_id,
        dataset_id=ds.id,
        question=payload.question,
        answer=response["answer"],
        evidence_json=json.dumps(response.get("evidence", [])),
        limitations_json=json.dumps(response.get("limitations", [])),
        recommendations_json=json.dumps(response.get("recommendations", [])),
        provider_used=response.get("provider_used", "local_analytical_engine"),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    response["id"] = record.id
    response["created_at"] = record.created_at.isoformat()
    return response


@router.post("/assistant")
def run_module_ai_assistant(payload: ModuleAssistantRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    ws = db.query(Workspace).filter(Workspace.id == payload.workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    if payload.dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.workspace_id == payload.workspace_id).first()
        if not ds:
            raise HTTPException(status_code=404, detail="Dataset not found in active workspace.")

    return ask_module_assistant(
        db=db,
        module=payload.module,
        workspace_id=payload.workspace_id,
        dataset_id=payload.dataset_id,
        question=payload.question,
        history=payload.history,
        extra=payload.extra,
    )
