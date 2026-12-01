from __future__ import annotations

import json
from typing import Any
from sqlalchemy.orm import Session

from app.analytics.insight_engine import generate_evidence_insights
from app.analytics.kpi_engine import compute_universal_analytics
from app.communication.campaign_service import evaluate_contact_eligibility
from app.core.security import is_pii_column
from app.forecasting.forecast_engine import inspect_forecast_eligibility, run_forecast
from app.lead_intelligence.lead_engine import score_and_analyze_leads
from app.models.models import (
    AutomationWorkflow,
    CommunicationCampaign,
    CustomerContact,
    Dataset,
    DatasetColumn,
    ForecastRun,
    LeadRecord,
    Workspace,
)
from app.services.file_parser import load_dataset_dataframe


def build_module_context(
    db: Session,
    module: str,
    workspace_id: int,
    dataset_id: int | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build strictly workspace-isolated, minimal, privacy-safe context for each module."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        return {"error": "Workspace not found."}

    ds: Dataset | None = None
    cols: list[DatasetColumn] = []
    df = None
    if dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.workspace_id == workspace_id).first()
        if ds:
            cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == ds.id).all()
            df = load_dataset_dataframe(ds.stored_path, ds.cleaned_path, ds.file_format, use_cleaned=True)

    base_ctx: dict[str, Any] = {
        "module": module,
        "workspace_name": ws.name,
        "currency": ws.currency,
        "dataset_name": ds.name if ds else None,
        "category": ds.confirmed_category if ds else None,
        "dataset_category": ds.confirmed_category if ds else None,
        "row_count": ds.row_count if ds else 0,
        "mapped_columns": {
            c.column_name: c.mapped_metric for c in cols if c.mapped_metric
        },
        "pii_excluded_from_general_analytics": [c.column_name for c in cols if is_pii_column(c.column_name)],
    }

    if module == "analyst" and ds and df is not None:
        analytics = compute_universal_analytics(df, cols, ds.confirmed_category, ws.currency)
        base_ctx["kpis"] = analytics["kpis"]
        base_ctx["unavailable_metrics"] = analytics["unavailable_metrics"]
        base_ctx["top_campaigns"] = analytics["campaign_comparison"][:8]
        base_ctx["channels"] = analytics["channel_comparison"][:8]
        base_ctx["period_comparison"] = analytics["period_comparison"]
        base_ctx["anomalies"] = analytics["anomalies"][:6]
        base_ctx["insights"] = generate_evidence_insights(analytics)
        base_ctx["general_summary"] = analytics["general_summary"]
        elig = inspect_forecast_eligibility(df, cols)
        base_ctx["forecast_eligible"] = elig["eligible"]

    elif module == "forecasting" and ds and df is not None:
        elig = inspect_forecast_eligibility(df, cols)
        base_ctx["forecast_eligibility"] = elig
        latest_run = (
            db.query(ForecastRun)
            .filter(ForecastRun.dataset_id == ds.id, ForecastRun.workspace_id == workspace_id)
            .order_by(ForecastRun.created_at.desc())
            .first()
        )
        if latest_run:
            pts = json.loads(latest_run.forecast_points_json or "[]")
            actual_pts = [p for p in pts if p.get("actual") is not None]
            pred_pts = [p for p in pts if p.get("predicted") is not None]
            base_ctx["latest_forecast"] = {
                "target_metric": latest_run.target_metric,
                "date_column": latest_run.date_column,
                "frequency": latest_run.frequency,
                "horizon_days": latest_run.horizon_days,
                "best_model": latest_run.best_model,
                "eligibility_notes": latest_run.eligibility_notes,
                "explanation": latest_run.explanation,
                "recent_actuals": actual_pts[-7:],
                "projected_sample": pred_pts[:5] + (pred_pts[-3:] if len(pred_pts) > 5 else []),
                "model_comparisons": [
                    {
                        "model_name": m.model_name,
                        "mae": m.mae,
                        "rmse": m.rmse,
                        "mape": m.mape,
                        "is_best": m.is_best,
                    }
                    for m in latest_run.metrics
                ],
            }

    elif module == "campaigns" and ds and df is not None:
        analytics = compute_universal_analytics(df, cols, ds.confirmed_category, ws.currency)
        base_ctx["kpis"] = analytics["kpis"]
        base_ctx["campaigns"] = analytics["campaign_comparison"][:15]
        base_ctx["channels"] = analytics["channel_comparison"][:10]
        base_ctx["anomalies"] = analytics["anomalies"][:8]
        base_ctx["period_comparison"] = analytics["period_comparison"]

    elif module == "automation":
        wfs = (
            db.query(AutomationWorkflow)
            .filter(AutomationWorkflow.workspace_id == workspace_id)
            .order_by(AutomationWorkflow.created_at.desc())
            .limit(15)
            .all()
        )
        base_ctx["existing_workflows"] = [
            {
                "id": w.id,
                "name": w.name,
                "trigger_type": w.trigger_type,
                "conditions": json.loads(w.conditions_json or "[]"),
                "actions": json.loads(w.actions_json or "[]"),
                "is_enabled": w.is_enabled,
            }
            for w in wfs
        ]
        base_ctx["supported_triggers"] = [
            "lead_score_threshold",
            "follow_up_overdue",
            "new_lead_added",
            "spend_limit_exceeded",
            "roas_below_target",
            "conversion_rate_drop",
            "dataset_uploaded",
            "comm_new_lead_welcome",
            "comm_follow_up_24h",
            "comm_abandoned_cart",
            "comm_reengagement",
            "comm_purchase_anniversary",
            "comm_positive_engagement",
        ]
        base_ctx["supported_actions"] = [
            "assign_priority",
            "create_task",
            "generate_email_draft",
            "create_alert",
            "generate_recommendation",
            "record_event",
        ]

    elif module == "lead_rescue" and ds and df is not None:
        # Read persisted LeadRecord rows if present; otherwise compute safely
        saved_leads = (
            db.query(LeadRecord)
            .filter(LeadRecord.dataset_id == ds.id, LeadRecord.workspace_id == workspace_id)
            .order_by(LeadRecord.score.desc())
            .limit(40)
            .all()
        )
        if saved_leads:
            rescue_rows = [l for l in saved_leads if l.rescue_flag]
            base_ctx["lead_summary"] = {
                "total_leads": len(saved_leads),
                "rescue_candidates": len(rescue_rows),
                "overdue_count": sum(1 for l in saved_leads if l.is_overdue),
            }
            # Mask raw emails/phones unless specifically drafting for one lead
            base_ctx["top_rescue_leads"] = [
                {
                    "id": l.id,
                    "name": l.lead_name,
                    "company": l.company_name,
                    "source": l.source,
                    "status": l.status,
                    "score": l.score,
                    "tier": l.tier,
                    "priority": l.priority,
                    "rescue_status": l.rescue_status,
                    "follow_up_date": l.follow_up_date,
                    "last_interaction": l.last_interaction,
                    "interest": l.interest,
                    "rescue_reason": l.rescue_reason,
                    "recommended_action": l.recommended_action,
                }
                for l in rescue_rows[:15]
            ]
        else:
            res = score_and_analyze_leads(df, cols, ds.confirmed_category)
            base_ctx["lead_summary"] = res.get("summary", {})
            base_ctx["top_rescue_leads"] = [
                {
                    "name": l["lead_name"],
                    "source": l["source"],
                    "status": l["status"],
                    "score": l["score"],
                    "tier": l["tier"],
                    "follow_up_date": l["follow_up_date"],
                    "interest": l["interest"],
                    "rescue_reason": l["rescue_reason"],
                }
                for l in res.get("rescue_opportunities", [])[:15]
            ]

    elif module == "communication":
        contacts = (
            db.query(CustomerContact)
            .filter(CustomerContact.workspace_id == workspace_id)
            .order_by(CustomerContact.id.desc())
            .limit(100)
            .all()
        )
        email_elig = 0
        sms_elig = 0
        wa_elig = 0
        locations: dict[str, int] = {}
        interests: dict[str, int] = {}
        statuses: dict[str, int] = {}
        follow_up_needed = 0
        sample_profiles = []
        for c in contacts:
            e_ok, _ = evaluate_contact_eligibility(db, workspace_id, c, "email", "promotional", 0, 0)
            s_ok, _ = evaluate_contact_eligibility(db, workspace_id, c, "sms", "promotional", 0, 0)
            w_ok, _ = evaluate_contact_eligibility(db, workspace_id, c, "whatsapp", "promotional", 0, 0)
            if e_ok:
                email_elig += 1
            if s_ok:
                sms_elig += 1
            if w_ok:
                wa_elig += 1
            if c.location:
                locations[c.location] = locations.get(c.location, 0) + 1
            if c.product_interest:
                interests[c.product_interest] = interests.get(c.product_interest, 0) + 1
            if c.lead_status:
                statuses[c.lead_status] = statuses.get(c.lead_status, 0) + 1
            if c.follow_up_date or (c.lead_status and "interest" in c.lead_status.lower()):
                follow_up_needed += 1
            if len(sample_profiles) < 5 and (e_ok or w_ok):
                sample_profiles.append(
                    {
                        "first_name": c.first_name or c.full_name,
                        "company_name": c.company_name,
                        "location": c.location,
                        "interest": c.product_interest,
                        "status": c.lead_status,
                        "previous_interactions": c.previous_interactions,
                        "email_eligible": e_ok,
                        "whatsapp_eligible": w_ok,
                    }
                )
        camps = (
            db.query(CommunicationCampaign)
            .filter(CommunicationCampaign.workspace_id == workspace_id)
            .order_by(CommunicationCampaign.created_at.desc())
            .limit(5)
            .all()
        )
        base_ctx["communication_summary"] = {
            "total_contacts": len(contacts),
            "email_eligible": email_elig,
            "sms_eligible": sms_elig,
            "whatsapp_eligible": wa_elig,
            "follow_up_candidates": follow_up_needed,
            "top_locations": locations,
            "top_interests": interests,
            "status_breakdown": statuses,
            "sample_eligible_profiles": sample_profiles,
            "recent_campaigns": [{"name": cp.name, "channel": cp.channel, "status": cp.status} for cp in camps],
        }

    if extra:
        base_ctx["extra"] = extra
    return base_ctx
