from __future__ import annotations

from typing import Any


def validate_assistant_response(
    module: str,
    raw: dict[str, Any],
    fallback: dict[str, Any],
    provider_used: str,
) -> dict[str, Any]:
    answer = str(raw.get("answer") or "").strip()
    if not answer:
        return fallback

    evidence = _ensure_str_list(raw.get("evidence")) or fallback.get("evidence", [])
    recommendations = _ensure_str_list(raw.get("recommendations")) or fallback.get("recommendations", [])
    limitations = _ensure_str_list(raw.get("limitations")) or fallback.get("limitations", [])

    out: dict[str, Any] = {
        "answer": answer,
        "evidence": evidence,
        "recommendations": recommendations,
        "limitations": limitations,
        "provider_used": provider_used,
    }

    if module == "automation":
        pw = raw.get("proposed_workflow")
        if isinstance(pw, dict) and pw.get("trigger_type"):
            out["proposed_workflow"] = _sanitize_workflow_proposal(pw, fallback.get("proposed_workflow"))
        elif fallback.get("proposed_workflow"):
            out["proposed_workflow"] = fallback["proposed_workflow"]

    if module == "communication":
        sr = raw.get("strategy_recommendation")
        if isinstance(sr, dict) and sr.get("recommended_channel"):
            out["strategy_recommendation"] = sr
        elif fallback.get("strategy_recommendation"):
            out["strategy_recommendation"] = fallback["strategy_recommendation"]

    if module == "campaigns" and isinstance(raw.get("proposed_task"), dict):
        out["proposed_task"] = raw["proposed_task"]
    elif fallback.get("proposed_task"):
        out["proposed_task"] = fallback["proposed_task"]

    return out


def _ensure_str_list(val: Any) -> list[str]:
    if not isinstance(val, list):
        return []
    return [str(x).strip() for x in val if str(x).strip()]


def _sanitize_workflow_proposal(pw: dict[str, Any], fb: dict[str, Any] | None) -> dict[str, Any]:
    allowed_triggers = {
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
    }
    allowed_actions = {
        "assign_priority",
        "create_task",
        "generate_email_draft",
        "create_alert",
        "generate_recommendation",
        "record_event",
    }
    trig = str(pw.get("trigger_type") or "")
    if trig not in allowed_triggers:
        trig = (fb or {}).get("trigger_type", "lead_score_threshold")

    raw_actions = pw.get("actions") if isinstance(pw.get("actions"), list) else []
    clean_actions = []
    for a in raw_actions:
        if isinstance(a, dict) and a.get("type") in allowed_actions:
            clean_actions.append({"type": a["type"], "config": a.get("config") if isinstance(a.get("config"), dict) else {}})
    if not clean_actions:
        clean_actions = (fb or {}).get("actions", [{"type": "create_task", "config": {"priority": "high"}}])

    raw_conds = pw.get("conditions") if isinstance(pw.get("conditions"), list) else []
    clean_conds = [
        {
            "field": str(c.get("field", "score")),
            "operator": str(c.get("operator", "gt")),
            "value": c.get("value", 0),
        }
        for c in raw_conds
        if isinstance(c, dict) and c.get("field")
    ]

    return {
        "name": str(pw.get("name") or (fb or {}).get("name") or "AI Proposed Workflow")[:160],
        "description": str(pw.get("description") or ""),
        "trigger_type": trig,
        "conditions": clean_conds,
        "actions": clean_actions,
        "require_approval": True,  # Always enforce human approval gate on AI-proposed workflows
        "logic_explanation": str(pw.get("logic_explanation") or (fb or {}).get("logic_explanation") or ""),
        "missing_conditions": _ensure_str_list(pw.get("missing_conditions")),
        "conflict_warnings": _ensure_str_list(pw.get("conflict_warnings")),
        "safeguards": _ensure_str_list(pw.get("safeguards")) or ["Approval gate enabled before executing external actions."],
    }
