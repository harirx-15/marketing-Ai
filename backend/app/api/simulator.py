from __future__ import annotations

import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.models import Scenario, Workspace
from app.schemas.schemas import ScenarioCalculateRequest, ScenarioInputs

router = APIRouter(prefix="/api/simulator", tags=["Scenario Simulator"])


def _compute_scenario_outputs(inp: ScenarioInputs) -> dict:
    raw_leads = inp.monthly_spend / inp.cost_per_lead if inp.cost_per_lead > 0 else 0.0
    effective_leads = min(raw_leads, float(inp.follow_up_capacity)) if inp.follow_up_capacity > 0 else raw_leads
    unhandled_leads = max(0.0, raw_leads - effective_leads)
    estimated_customers = effective_leads * (inp.conversion_rate_pct / 100.0)
    estimated_revenue = estimated_customers * inp.average_order_value
    cac = (inp.monthly_spend / estimated_customers) if estimated_customers > 0 else 0.0
    roas = (estimated_revenue / inp.monthly_spend) if inp.monthly_spend > 0 else 0.0
    roi_pct = ((estimated_revenue - inp.monthly_spend) / inp.monthly_spend * 100.0) if inp.monthly_spend > 0 else 0.0

    # Channel budget breakdown
    total_pct = sum(inp.channel_allocation.values()) or 100.0
    budget_by_channel = {
        ch: round(inp.monthly_spend * (pct / total_pct), 2)
        for ch, pct in inp.channel_allocation.items()
    }

    return {
        "estimated_raw_leads": round(raw_leads, 1),
        "effective_leads_worked": round(effective_leads, 1),
        "unhandled_leads_capacity_gap": round(unhandled_leads, 1),
        "estimated_conversions": round(estimated_customers, 1),
        "estimated_revenue": round(estimated_revenue, 2),
        "effective_cpl": round(inp.cost_per_lead, 2),
        "estimated_cac": round(cac, 2),
        "estimated_roas": round(roas, 2),
        "estimated_roi_pct": round(roi_pct, 1),
        "budget_by_channel": budget_by_channel,
    }


@router.post("/calculate")
def calculate_and_optionally_save(
    payload: ScenarioCalculateRequest,
    db: Session = Depends(get_db),
) -> dict:
    base_out = _compute_scenario_outputs(payload.base_inputs)
    adj_out = _compute_scenario_outputs(payload.adjusted_inputs)
    deltas = {
        "revenue_delta": round(adj_out["estimated_revenue"] - base_out["estimated_revenue"], 2),
        "conversions_delta": round(adj_out["estimated_conversions"] - base_out["estimated_conversions"], 1),
        "leads_delta": round(adj_out["effective_leads_worked"] - base_out["effective_leads_worked"], 1),
        "roas_delta": round(adj_out["estimated_roas"] - base_out["estimated_roas"], 2),
        "roi_pct_delta": round(adj_out["estimated_roi_pct"] - base_out["estimated_roi_pct"], 1),
    }

    saved_id = None
    if payload.save and payload.workspace_id:
        ws = db.query(Workspace).filter(Workspace.id == payload.workspace_id).first()
        if not ws:
            raise HTTPException(status_code=404, detail="Workspace not found.")
        rec = Scenario(
            workspace_id=payload.workspace_id,
            name=payload.name.strip() or "Scenario",
            notes=payload.notes.strip(),
            base_inputs_json=json.dumps(payload.base_inputs.model_dump()),
            adjusted_inputs_json=json.dumps(payload.adjusted_inputs.model_dump()),
            base_outputs_json=json.dumps(base_out),
            adjusted_outputs_json=json.dumps(adj_out),
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        saved_id = rec.id

    return {
        "saved_id": saved_id,
        "simulation_disclaimer": "Scenario Simulation: outputs reflect user-configured what-if assumptions, NOT historical results or statistical AI forecasts.",
        "base_outputs": base_out,
        "adjusted_outputs": adj_out,
        "deltas": deltas,
    }


@router.get("/saved")
def list_saved_scenarios(workspace_id: int, db: Session = Depends(get_db)) -> list[dict]:
    rows = (
        db.query(Scenario)
        .filter(Scenario.workspace_id == workspace_id)
        .order_by(Scenario.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "name": r.name,
            "notes": r.notes,
            "base_inputs": json.loads(r.base_inputs_json),
            "adjusted_inputs": json.loads(r.adjusted_inputs_json),
            "base_outputs": json.loads(r.base_outputs_json),
            "adjusted_outputs": json.loads(r.adjusted_outputs_json),
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.delete("/saved/{scenario_id}")
def delete_saved_scenario(scenario_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    rec = db.query(Scenario).filter(Scenario.id == scenario_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Scenario not found.")
    db.delete(rec)
    db.commit()
    return {"message": "Scenario deleted."}
