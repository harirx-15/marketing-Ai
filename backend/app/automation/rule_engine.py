from __future__ import annotations

import json
from typing import Any
from sqlalchemy.orm import Session

from app.analytics.kpi_engine import compute_universal_analytics
from app.lead_intelligence.lead_engine import draft_lead_follow_up_message, score_and_analyze_leads
from app.models.models import (
    AutomationWorkflow,
    Dataset,
    DatasetColumn,
    TaskItem,
    WorkflowExecution,
    Workspace,
)
from app.services.file_parser import load_dataset_dataframe


def evaluate_workflow(
    db: Session,
    workflow: AutomationWorkflow,
    dataset: Dataset | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Evaluate a TRIGGER -> CONDITION -> ACTION workflow against real workspace/dataset state."""
    if workflow.trigger_type.startswith("comm_"):
        from app.communication.automation_bridge import run_communication_journey_workflow
        return run_communication_journey_workflow(db, workflow, dry_run=dry_run)

    if not workflow.is_enabled and not dry_run:
        rec = WorkflowExecution(
            workflow_id=workflow.id,
            workspace_id=workflow.workspace_id,
            dataset_id=dataset.id if dataset else None,
            status="skipped",
            matched_count=0,
            trigger_summary="Workflow is disabled.",
            actions_output_json="[]",
        )
        db.add(rec)
        db.commit()
        return {"status": "skipped", "matched_count": 0, "trigger_summary": "Workflow is disabled.", "actions_output": []}

    conditions = json.loads(workflow.conditions_json or "[]")
    actions = json.loads(workflow.actions_json or "[]")

    # Resolve target dataset if not explicitly provided
    if dataset is None:
        dataset = (
            db.query(Dataset)
            .filter(Dataset.workspace_id == workflow.workspace_id)
            .order_by(Dataset.updated_at.desc())
            .first()
        )

    matched_items: list[dict[str, Any]] = []
    trigger_summary = f"Evaluated trigger '{workflow.trigger_type}'"

    try:
        if dataset is not None:
            ws = db.query(Workspace).filter(Workspace.id == workflow.workspace_id).first()
            cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == dataset.id).all()
            df = load_dataset_dataframe(dataset.stored_path, dataset.cleaned_path, dataset.file_format, use_cleaned=True)

            if workflow.trigger_type in ("lead_score_threshold", "follow_up_overdue", "new_lead_added"):
                lead_res = score_and_analyze_leads(df, cols, dataset.confirmed_category)
                if not lead_res["applicable"]:
                    trigger_summary = "Dataset does not contain lead records; 0 leads matched."
                else:
                    for lead in lead_res["leads"]:
                        if _match_all_conditions(lead, conditions, workflow.trigger_type):
                            matched_items.append({"kind": "lead", "label": lead["lead_name"], "data": lead})
                    trigger_summary = f"Evaluated {len(lead_res['leads'])} lead(s) in '{dataset.name}'; {len(matched_items)} matched."
            else:
                # Aggregate KPI / Campaign triggers
                analytics = compute_universal_analytics(df, cols, dataset.confirmed_category, ws.currency if ws else "INR")
                kpi_dict = {k["key"]: k["value"] for k in analytics["kpis"]}
                kpi_dict["row_count"] = analytics["row_count"]
                kpi_dict["dataset_name"] = dataset.name

                # Check campaign-level matches first if conditions reference campaign/roas/spend/conversions
                campaigns = analytics.get("campaign_comparison", [])
                if campaigns and any(c.get("field") in ("roas", "spend", "conversions", "cpa", "ctr_pct", "cpc") for c in conditions):
                    for camp in campaigns:
                        ctx_item = {**kpi_dict, **camp, "spend": camp.get("spend", 0), "roas": camp.get("roas", 0)}
                        if _match_all_conditions(ctx_item, conditions, workflow.trigger_type):
                            matched_items.append({"kind": "campaign", "label": camp["name"], "data": ctx_item})
                    trigger_summary = f"Evaluated {len(campaigns)} campaign(s) in '{dataset.name}'; {len(matched_items)} matched."
                else:
                    if _match_all_conditions(kpi_dict, conditions, workflow.trigger_type):
                        matched_items.append({"kind": "dataset", "label": dataset.name, "data": kpi_dict})
                    trigger_summary = f"Evaluated dataset KPIs for '{dataset.name}'; {len(matched_items)} rule match(es)."
        else:
            trigger_summary = "No dataset in workspace to evaluate against."

        actions_output: list[dict[str, Any]] = []
        status = "dry_run" if dry_run else ("pending_approval" if (workflow.require_approval and matched_items) else "completed")

        for item in matched_items[:20]:
            for act in actions:
                act_type = act.get("type", "record_event")
                act_cfg = act.get("config", {})
                out = _build_action_output(workflow, act_type, act_cfg, item)
                actions_output.append(out)

                if not dry_run:
                    task_status = "pending_approval" if (workflow.require_approval or act_type == "generate_email_draft") else "open"
                    db.add(
                        TaskItem(
                            workspace_id=workflow.workspace_id,
                            workflow_execution_id=None,  # linked right after flush
                            title=out["title"],
                            description=out["description"],
                            priority=out.get("priority", "medium"),
                            status=task_status,
                            action_type=act_type,
                            draft_content=out.get("draft_content", ""),
                            target_ref=item["label"],
                        )
                    )

        exec_rec = WorkflowExecution(
            workflow_id=workflow.id,
            workspace_id=workflow.workspace_id,
            dataset_id=dataset.id if dataset else None,
            status=status,
            matched_count=len(matched_items),
            trigger_summary=trigger_summary,
            actions_output_json=json.dumps(actions_output),
        )
        db.add(exec_rec)
        db.flush()

        # Link newly created tasks in this transaction if any
        if not dry_run and actions_output:
            recent_tasks = (
                db.query(TaskItem)
                .filter(TaskItem.workspace_id == workflow.workspace_id, TaskItem.workflow_execution_id.is_(None))
                .order_by(TaskItem.id.desc())
                .limit(len(actions_output))
                .all()
            )
            for t in recent_tasks:
                t.workflow_execution_id = exec_rec.id

        db.commit()
        return {
            "execution_id": exec_rec.id,
            "status": status,
            "matched_count": len(matched_items),
            "trigger_summary": trigger_summary,
            "actions_output": actions_output,
        }
    except Exception as exc:
        exec_rec = WorkflowExecution(
            workflow_id=workflow.id,
            workspace_id=workflow.workspace_id,
            dataset_id=dataset.id if dataset else None,
            status="failed",
            matched_count=0,
            trigger_summary=trigger_summary,
            actions_output_json="[]",
            error_message=str(exc),
        )
        db.add(exec_rec)
        db.commit()
        return {
            "execution_id": exec_rec.id,
            "status": "failed",
            "matched_count": 0,
            "trigger_summary": trigger_summary,
            "actions_output": [],
            "error_message": str(exc),
        }


def _match_all_conditions(record: dict[str, Any], conditions: list[dict[str, Any]], trigger_type: str) -> bool:
    if trigger_type == "follow_up_overdue" and not conditions:
        return bool(record.get("is_overdue") or record.get("rescue_flag"))
    if not conditions:
        return True

    for cond in conditions:
        field = cond.get("field", "")
        op = cond.get("operator", "gt")
        target = cond.get("value")
        actual = record.get(field)

        # Normalize aliases
        if actual is None and field == "lead_score":
            actual = record.get("score")
        if actual is None and field == "spend":
            actual = record.get("total_spend")
        if actual is None and field == "conversion_rate":
            actual = record.get("conversion_rate")

        if actual is None:
            return False

        try:
            if op == "gt":
                if not (float(actual) > float(target)):
                    return False
            elif op == "gte":
                if not (float(actual) >= float(target)):
                    return False
            elif op == "lt":
                if not (float(actual) < float(target)):
                    return False
            elif op == "lte":
                if not (float(actual) <= float(target)):
                    return False
            elif op == "eq":
                if str(actual).lower() != str(target).lower():
                    return False
            elif op == "contains":
                if str(target).lower() not in str(actual).lower():
                    return False
            elif op == "is_true":
                if not bool(actual):
                    return False
        except (ValueError, TypeError):
            return False
    return True


def _build_action_output(
    workflow: AutomationWorkflow, act_type: str, cfg: dict[str, Any], item: dict[str, Any]
) -> dict[str, Any]:
    label = item["label"]
    data = item["data"]

    if act_type == "generate_email_draft":
        draft = draft_lead_follow_up_message(data, channel=cfg.get("channel", "email"))
        return {
            "action_type": act_type,
            "title": f"Review email draft for {label}",
            "description": f"Generated by workflow '{workflow.name}'. Requires human approval before sending.",
            "priority": cfg.get("priority", "high"),
            "draft_content": f"Subject: {draft['subject']}\n\n{draft['body']}",
            "requires_approval": True,
        }
    if act_type == "assign_priority":
        prio = cfg.get("priority", "high")
        return {
            "action_type": act_type,
            "title": f"Assign {prio.upper()} priority: {label}",
            "description": f"Flagged by '{workflow.name}' (score={data.get('score', 'N/A')}).",
            "priority": prio,
            "requires_approval": workflow.require_approval,
        }
    if act_type == "create_alert":
        return {
            "action_type": act_type,
            "title": f"Alert: {workflow.name} triggered for {label}",
            "description": cfg.get("message") or f"Threshold condition met on {label}.",
            "priority": cfg.get("priority", "high"),
            "requires_approval": workflow.require_approval,
        }
    return {
        "action_type": act_type,
        "title": f"{act_type.replace('_', ' ').title()}: {label}",
        "description": cfg.get("note") or f"Automated action queued by '{workflow.name}'.",
        "priority": cfg.get("priority", "medium"),
        "requires_approval": workflow.require_approval,
    }
