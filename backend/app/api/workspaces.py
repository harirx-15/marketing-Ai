from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.models import Dataset, Workspace
from app.schemas.schemas import WorkspaceCreate, WorkspaceOut, WorkspaceUpdate

router = APIRouter(prefix="/api/workspaces", tags=["Workspaces"])


def _to_workspace_out(ws: Workspace, dataset_count: int) -> WorkspaceOut:
    return WorkspaceOut(
        id=ws.id,
        name=ws.name,
        industry=ws.industry,
        description=ws.description,
        currency=ws.currency,
        is_demo=ws.is_demo,
        dataset_count=dataset_count,
        created_at=ws.created_at,
        updated_at=ws.updated_at,
    )


@router.get("", response_model=list[WorkspaceOut])
def list_workspaces(db: Session = Depends(get_db)) -> list[WorkspaceOut]:
    counts = dict(
        db.query(Dataset.workspace_id, func.count(Dataset.id))
        .group_by(Dataset.workspace_id)
        .all()
    )
    workspaces = db.query(Workspace).order_by(Workspace.created_at.asc()).all()
    return [_to_workspace_out(ws, counts.get(ws.id, 0)) for ws in workspaces]


@router.post("", response_model=WorkspaceOut, status_code=status.HTTP_201_CREATED)
def create_workspace(payload: WorkspaceCreate, db: Session = Depends(get_db)) -> WorkspaceOut:
    ws = Workspace(
        name=payload.name.strip(),
        industry=payload.industry.strip() or "General",
        description=payload.description.strip(),
        currency=payload.currency.strip().upper() or "INR",
        is_demo=False,
    )
    db.add(ws)
    db.commit()
    db.refresh(ws)
    return _to_workspace_out(ws, 0)


@router.get("/{workspace_id}", response_model=WorkspaceOut)
def get_workspace(workspace_id: int, db: Session = Depends(get_db)) -> WorkspaceOut:
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    count = db.query(func.count(Dataset.id)).filter(Dataset.workspace_id == workspace_id).scalar() or 0
    return _to_workspace_out(ws, count)


@router.patch("/{workspace_id}", response_model=WorkspaceOut)
def update_workspace(
    workspace_id: int,
    payload: WorkspaceUpdate,
    db: Session = Depends(get_db),
) -> WorkspaceOut:
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    if payload.name is not None:
        ws.name = payload.name.strip()
    if payload.industry is not None:
        ws.industry = payload.industry.strip() or "General"
    if payload.description is not None:
        ws.description = payload.description.strip()
    if payload.currency is not None:
        ws.currency = payload.currency.strip().upper() or ws.currency
    db.commit()
    db.refresh(ws)
    count = db.query(func.count(Dataset.id)).filter(Dataset.workspace_id == workspace_id).scalar() or 0
    return _to_workspace_out(ws, count)


@router.delete("/{workspace_id}", status_code=status.HTTP_200_OK)
def delete_workspace(workspace_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")

    # Clean up stored dataset files belonging to this workspace
    from pathlib import Path
    from app.core.config import get_settings
    from app.core.security import resolve_safe_path

    settings = get_settings()
    datasets = db.query(Dataset).filter(Dataset.workspace_id == workspace_id).all()
    for ds in datasets:
        for path_str in (ds.stored_path, ds.cleaned_path):
            if path_str:
                try:
                    p = resolve_safe_path(settings.storage_dir, Path(path_str))
                    if p.exists():
                        p.unlink()
                except Exception:
                    pass

    db.delete(ws)
    db.commit()
    return {"message": f"Workspace '{ws.name}' and its associated datasets were deleted."}
