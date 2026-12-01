from __future__ import annotations

import json
import shutil
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.datasets import persist_new_dataset_from_file
from app.core.config import get_settings
from app.core.security import generate_safe_filename, resolve_safe_path
from app.database.session import get_db
from app.demo.sample_generator import SAMPLE_CATALOG, ensure_sample_files
from app.models.models import AutomationWorkflow, Dataset, Workspace

router = APIRouter(prefix="/api/demo", tags=["Demo Mode"])


@router.get("/catalog")
def get_demo_catalog() -> list[dict]:
    ensure_sample_files()
    return SAMPLE_CATALOG


@router.post("/bootstrap")
def bootstrap_demo_workspace(db: Session = Depends(get_db)) -> dict:
    """Create or return a clearly labeled Demo Workspace populated with synthetic datasets & workflows."""
    paths = ensure_sample_files()
    settings = get_settings()

    demo_ws = db.query(Workspace).filter(Workspace.is_demo.is_(True)).first()
    if not demo_ws:
        demo_ws = Workspace(
            name="Demo Agency Client — Horizon Retail (Synthetic Data)",
            industry="E-commerce & Omnichannel Marketing",
            description="Clearly labeled synthetic demo workspace showcasing Digital Ads, CRM Leads, E-commerce, and Forecasting.",
            currency="INR",
            is_demo=True,
        )
        db.add(demo_ws)
        db.commit()
        db.refresh(demo_ws)

    existing_names = {
        d.name for d in db.query(Dataset).filter(Dataset.workspace_id == demo_ws.id).all()
    }

    created_datasets = []
    for item in SAMPLE_CATALOG:
        if item["title"] in existing_names:
            continue
        src_path = paths[item["key"]]
        safe_name = generate_safe_filename(src_path.name, demo_ws.id)
        dest_path = resolve_safe_path(settings.uploads_dir, settings.uploads_dir / safe_name)
        shutil.copy2(src_path, dest_path)

        ds = persist_new_dataset_from_file(
            db=db,
            workspace_id=demo_ws.id,
            name=item["title"],
            original_filename=src_path.name,
            stored_path=dest_path,
            file_format=item["format"],
            file_size_bytes=dest_path.stat().st_size,
            is_demo=True,
        )
        created_datasets.append({"id": ds.id, "name": ds.name, "category": ds.confirmed_category})

    # Seed two example automation workflows if workspace has none
    if db.query(AutomationWorkflow).filter(AutomationWorkflow.workspace_id == demo_ws.id).count() == 0:
        db.add(
            AutomationWorkflow(
                workspace_id=demo_ws.id,
                name="High-Intent Lead Follow-Up Rescue",
                description="Flags leads scoring >= 75 with overdue follow-ups and drafts a reviewable outreach email.",
                trigger_type="lead_score_threshold",
                trigger_config_json=json.dumps({"dataset_type": "crm_leads"}),
                conditions_json=json.dumps([
                    {"field": "score", "operator": "gte", "value": 75},
                    {"field": "is_overdue", "operator": "is_true", "value": True},
                ]),
                actions_json=json.dumps([
                    {"type": "assign_priority", "config": {"priority": "high"}},
                    {"type": "generate_email_draft", "config": {"channel": "email"}},
                ]),
                require_approval=True,
                is_enabled=True,
            )
        )
        db.add(
            AutomationWorkflow(
                workspace_id=demo_ws.id,
                name="Low ROAS Campaign Spend Guardrail",
                description="Alerts the marketing team when any campaign spends > 50,000 with ROAS below 1.2x.",
                trigger_type="roas_below_target",
                trigger_config_json=json.dumps({"dataset_type": "digital_advertising"}),
                conditions_json=json.dumps([
                    {"field": "spend", "operator": "gt", "value": 50000},
                    {"field": "roas", "operator": "lt", "value": 1.2},
                ]),
                actions_json=json.dumps([
                    {"type": "create_alert", "config": {"priority": "high", "message": "High spend with ROAS < 1.2x detected. Review targeting."}},
                ]),
                require_approval=True,
                is_enabled=True,
            )
        )
        db.commit()

    return {
        "workspace_id": demo_ws.id,
        "workspace_name": demo_ws.name,
        "is_demo": True,
        "datasets_loaded": len(created_datasets),
        "message": "Demo workspace ready. All datasets in this workspace are synthetic demo data.",
    }


@router.post("/load-sample/{sample_key}")
def load_single_sample_into_workspace(
    sample_key: str,
    workspace_id: int,
    db: Session = Depends(get_db),
) -> dict:
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")

    paths = ensure_sample_files()
    meta = next((m for m in SAMPLE_CATALOG if m["key"] == sample_key), None)
    if not meta or sample_key not in paths:
        raise HTTPException(status_code=404, detail="Sample dataset not found.")

    settings = get_settings()
    src_path = paths[sample_key]
    safe_name = generate_safe_filename(src_path.name, workspace_id)
    dest_path = resolve_safe_path(settings.uploads_dir, settings.uploads_dir / safe_name)
    shutil.copy2(src_path, dest_path)

    ds = persist_new_dataset_from_file(
        db=db,
        workspace_id=workspace_id,
        name=meta["title"],
        original_filename=src_path.name,
        stored_path=dest_path,
        file_format=meta["format"],
        file_size_bytes=dest_path.stat().st_size,
        is_demo=True,
    )
    return {"dataset_id": ds.id, "name": ds.name, "is_demo": True}
