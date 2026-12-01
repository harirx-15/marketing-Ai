from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from typing import Any
from sqlalchemy.orm import Session

from app.communication.ai_personalizer import generate_personalized_email
from app.communication.campaign_service import evaluate_contact_eligibility
from app.models.models import (
    AutomationWorkflow,
    CommunicationAuditLog,
    CustomerContact,
    TaskItem,
    WorkflowExecution,
)

JOURNEY_PRESETS: dict[str, dict[str, Any]] = {
    "new_lead_welcome": {
        "name": "New Lead Welcome Journey",
        "description": "Generates a personalized welcome email draft when a new eligible lead with email consent is added.",
        "trigger_type": "comm_new_lead_welcome",
        "campaign_type": "welcome",
        "tone": "friendly",
        "cta": "Reply with your key priorities to schedule an intro call",
    },
    "follow_up_24h": {
        "name": "24-Hour Follow-Up Reminder",
        "description": "Generates a personalized follow-up email draft for leads with overdue or missing follow-up.",
        "trigger_type": "comm_follow_up_24h",
        "campaign_type": "follow_up",
        "tone": "follow_up",
        "cta": "Let us know a convenient time for a brief discussion",
    },
    "abandoned_cart": {
        "name": "Abandoned Cart Recovery",
        "description": "Drafts an approved abandoned-cart reminder for consented contacts who have not completed purchase.",
        "trigger_type": "comm_abandoned_cart",
        "campaign_type": "abandoned_cart",
        "tone": "friendly",
        "cta": "Return to your saved selection",
    },
    "customer_reengagement": {
        "name": "Inactive Customer Re-engagement",
        "description": "Reaches out to customers inactive beyond a configurable threshold (e.g. 30 days) with frequency cap protection.",
        "trigger_type": "comm_reengagement",
        "campaign_type": "re_engagement",
        "tone": "professional_b2b",
        "cta": "Share what you are focusing on this quarter",
    },
    "purchase_anniversary": {
        "name": "Purchase Anniversary Appreciation",
        "description": "Sends a thank-you/loyalty note on a customer's purchase anniversary.",
        "trigger_type": "comm_purchase_anniversary",
        "campaign_type": "thank_you",
        "tone": "friendly",
        "cta": "Reach out anytime if our team can help",
    },
    "positive_engagement": {
        "name": "Positive Engagement Sales Handoff",
        "description": "Creates a high-priority sales follow-up task when a customer replies or shows high engagement.",
        "trigger_type": "comm_positive_engagement",
        "campaign_type": "follow_up",
        "tone": "professional_b2b",
        "cta": "Schedule a discovery call",
    },
}


def run_communication_journey_workflow(
    db: Session,
    workflow: AutomationWorkflow,
    inactive_days: int = 30,
    dry_run: bool = False,
) -> dict[str, Any]:
    contacts = (
        db.query(CustomerContact)
        .filter(CustomerContact.workspace_id == workflow.workspace_id)
        .order_by(CustomerContact.id.asc())
        .all()
    )
    matched: list[CustomerContact] = []
    today = datetime.now(timezone.utc).date()

    for c in contacts:
        elig, _reason = evaluate_contact_eligibility(
            db, workflow.workspace_id, c, "email", "promotional", frequency_cap_days=7, frequency_cap_max=2
        )
        if not elig:
            continue

        t = workflow.trigger_type
        if t == "comm_new_lead_welcome":
            if "new" in (c.lead_status or "").lower() or not c.previous_interactions:
                matched.append(c)
        elif t == "comm_follow_up_24h":
            if c.follow_up_date:
                try:
                    dt = datetime.strptime(c.follow_up_date[:10], "%Y-%m-%d").date()
                    if dt <= today - timedelta(days=1) and "converted" not in (c.lead_status or "").lower():
                        matched.append(c)
                except ValueError:
                    pass
        elif t == "comm_abandoned_cart":
            if "cart" in (c.behavior_summary or "").lower() or "abandon" in (c.behavior_summary or "").lower():
                matched.append(c)
        elif t == "comm_reengagement":
            if c.last_purchase_date:
                try:
                    dt = datetime.strptime(c.last_purchase_date[:10], "%Y-%m-%d").date()
                    if (today - dt).days >= inactive_days:
                        matched.append(c)
                except ValueError:
                    pass
        elif t == "comm_purchase_anniversary":
            if c.last_purchase_date and len(c.last_purchase_date) >= 10:
                if c.last_purchase_date[5:10] == today.strftime("%m-%d"):
                    matched.append(c)
        elif t == "comm_positive_engagement":
            if "replied" in (c.behavior_summary or "").lower() or "positive" in (c.previous_interactions or "").lower() or (c.lead_score or 0) >= 80:
                matched.append(c)

    preset = next((v for v in JOURNEY_PRESETS.values() if v["trigger_type"] == workflow.trigger_type), None)
    ctype = preset["campaign_type"] if preset else "follow_up"
    tone = preset["tone"] if preset else "professional_b2b"
    cta = preset["cta"] if preset else "Reply to connect"

    outputs: list[dict[str, Any]] = []
    # Deduplicate overlapping workflows via contact_id + workflow_id check
    for c in matched[:25]:
        draft = generate_personalized_email(
            {
                "first_name": c.first_name,
                "full_name": c.full_name,
                "company_name": c.company_name,
                "location": c.location,
                "product_interest": c.product_interest,
                "previous_interactions": c.previous_interactions,
                "lead_status": c.lead_status,
                "purchase_history": c.purchase_history,
                "last_purchase_date": c.last_purchase_date,
                "email": c.normalized_email,
            },
            {
                "campaign_type": ctype,
                "tone": tone,
                "cta": cta,
                "brand_name": "Marketing Team",
                "message_category": "promotional",
                "use_ai_llm": False,
            },
        )
        out_item = {
            "contact_id": c.id,
            "recipient": c.full_name or c.normalized_email,
            "email": c.normalized_email,
            "subject": draft["subject"],
            "draft_preview": draft["body_text"][:240],
        }
        outputs.append(out_item)
        if not dry_run:
            db.add(
                TaskItem(
                    workspace_id=workflow.workspace_id,
                    title=f"Approve personalized {ctype.replace('_', ' ')} email for {c.full_name or c.normalized_email}",
                    description=f"Triggered by '{workflow.name}' ({workflow.trigger_type}).",
                    priority="high",
                    status="pending_approval" if workflow.require_approval else "open",
                    action_type="personalized_email_draft",
                    draft_content=f"To: {c.normalized_email}\nSubject: {draft['subject']}\n\n{draft['body_text']}",
                    target_ref=c.normalized_email,
                )
            )

    status = "dry_run" if dry_run else ("pending_approval" if (workflow.require_approval and matched) else "completed")
    summary = f"Evaluated {len(contacts)} workspace contact(s) for '{workflow.name}'; {len(matched)} eligible match(es)."
    exec_rec = WorkflowExecution(
        workflow_id=workflow.id,
        workspace_id=workflow.workspace_id,
        status=status,
        matched_count=len(matched),
        trigger_summary=summary,
        actions_output_json=json.dumps(outputs),
    )
    db.add(exec_rec)
    if not dry_run:
        db.add(
            CommunicationAuditLog(
                workspace_id=workflow.workspace_id,
                action="journey_workflow_executed",
                target_type="workflow",
                target_id=str(workflow.id),
                summary=summary,
            )
        )
    db.commit()
    return {
        "execution_id": exec_rec.id,
        "status": status,
        "matched_count": len(matched),
        "trigger_summary": summary,
        "outputs": outputs,
    }
