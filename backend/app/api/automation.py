from __future__ import annotations

import json
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.automation.rule_engine import evaluate_workflow
from app.database.session import get_db
from app.models.models import (
    AutomationWorkflow,
    Dataset,
    TaskItem,
    WorkflowExecution,
    Workspace,
)
from app.schemas.schemas import (
    TaskStatusUpdate,
    WorkflowCreate,
    WorkflowRunRequest,
    WorkflowUpdate,
)

router = APIRouter(prefix="/api/automation", tags=["Automation Studio"])


def _wf_to_dict(wf: AutomationWorkflow) -> dict:
    return {
        "id": wf.id,
        "workspace_id": wf.workspace_id,
        "name": wf.name,
        "description": wf.description,
        "trigger_type": wf.trigger_type,
        "trigger_config": json.loads(wf.trigger_config_json or "{}"),
        "conditions": json.loads(wf.conditions_json or "[]"),
        "actions": json.loads(wf.actions_json or "[]"),
        "require_approval": wf.require_approval,
        "is_enabled": wf.is_enabled,
        "created_at": wf.created_at.isoformat(),
        "updated_at": wf.updated_at.isoformat(),
    }


@router.get("/workflows")
def list_workflows(workspace_id: int, db: Session = Depends(get_db)) -> list[dict]:
    wfs = (
        db.query(AutomationWorkflow)
        .filter(AutomationWorkflow.workspace_id == workspace_id)
        .order_by(AutomationWorkflow.created_at.desc())
        .all()
    )
    return [_wf_to_dict(w) for w in wfs]


@router.post("/workflows", status_code=status.HTTP_201_CREATED)
def create_workflow(payload: WorkflowCreate, db: Session = Depends(get_db)) -> dict:
    ws = db.query(Workspace).filter(Workspace.id == payload.workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")

    wf = AutomationWorkflow(
        workspace_id=payload.workspace_id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        trigger_type=payload.trigger_type,
        trigger_config_json=json.dumps(payload.trigger_config),
        conditions_json=json.dumps([c.model_dump() for c in payload.conditions]),
        actions_json=json.dumps([a.model_dump() for a in payload.actions]),
        require_approval=payload.require_approval,
        is_enabled=payload.is_enabled,
    )
    db.add(wf)
    db.commit()
    db.refresh(wf)
    return _wf_to_dict(wf)


@router.patch("/workflows/{workflow_id}")
def update_workflow(workflow_id: int, payload: WorkflowUpdate, db: Session = Depends(get_db)) -> dict:
    wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == workflow_id).first()
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found.")

    if payload.name is not None:
        wf.name = payload.name.strip()
    if payload.description is not None:
        wf.description = payload.description.strip()
    if payload.trigger_type is not None:
        wf.trigger_type = payload.trigger_type
    if payload.trigger_config is not None:
        wf.trigger_config_json = json.dumps(payload.trigger_config)
    if payload.conditions is not None:
        wf.conditions_json = json.dumps([c.model_dump() for c in payload.conditions])
    if payload.actions is not None:
        wf.actions_json = json.dumps([a.model_dump() for a in payload.actions])
    if payload.require_approval is not None:
        wf.require_approval = payload.require_approval
    if payload.is_enabled is not None:
        wf.is_enabled = payload.is_enabled

    db.commit()
    db.refresh(wf)
    return _wf_to_dict(wf)


@router.delete("/workflows/{workflow_id}")
def delete_workflow(workflow_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == workflow_id).first()
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    db.delete(wf)
    db.commit()
    return {"message": "Workflow deleted."}


@router.post("/workflows/{workflow_id}/run")
def run_workflow(workflow_id: int, payload: WorkflowRunRequest, db: Session = Depends(get_db)) -> dict:
    wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == workflow_id).first()
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found.")

    dataset = None
    if payload.dataset_id:
        dataset = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.workspace_id == wf.workspace_id).first()
        if not dataset:
            raise HTTPException(status_code=404, detail="Dataset not found in this workspace.")

    return evaluate_workflow(db=db, workflow=wf, dataset=dataset, dry_run=payload.dry_run)


@router.get("/executions")
def list_executions(workspace_id: int, db: Session = Depends(get_db)) -> list[dict]:
    rows = (
        db.query(WorkflowExecution)
        .filter(WorkflowExecution.workspace_id == workspace_id)
        .order_by(WorkflowExecution.executed_at.desc())
        .limit(50)
        .all()
    )
    wf_names = {
        w.id: w.name
        for w in db.query(AutomationWorkflow).filter(AutomationWorkflow.workspace_id == workspace_id).all()
    }
    return [
        {
            "id": r.id,
            "workflow_id": r.workflow_id,
            "workflow_name": wf_names.get(r.workflow_id, f"Workflow #{r.workflow_id}"),
            "dataset_id": r.dataset_id,
            "status": r.status,
            "matched_count": r.matched_count,
            "trigger_summary": r.trigger_summary,
            "actions_output": json.loads(r.actions_output_json or "[]"),
            "error_message": r.error_message,
            "executed_at": r.executed_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/tasks")
def list_tasks(workspace_id: int, db: Session = Depends(get_db)) -> list[dict]:
    rows = (
        db.query(TaskItem)
        .filter(TaskItem.workspace_id == workspace_id)
        .order_by(TaskItem.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": t.id,
            "title": t.title,
            "description": t.description,
            "priority": t.priority,
            "status": t.status,
            "action_type": t.action_type,
            "draft_content": t.draft_content,
            "target_ref": t.target_ref,
            "created_at": t.created_at.isoformat(),
        }
        for t in rows
    ]


@router.patch("/tasks/{task_id}")
def update_task_status(task_id: int, payload: TaskStatusUpdate, db: Session = Depends(get_db)) -> dict:
    task = db.query(TaskItem).filter(TaskItem.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    task.status = payload.status
    db.commit()
    db.refresh(task)
    return {
        "id": task.id,
        "status": task.status,
        "title": task.title,
    }
