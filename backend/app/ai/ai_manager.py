from __future__ import annotations

import json
import logging
import re
from typing import Any
from sqlalchemy.orm import Session

from app.ai.ai_analyst import _deterministic_analytical_answer
from app.ai.context_builder import build_module_context
from app.ai.error_handler import AIProviderError
from app.ai.key_manager import get_effective_api_key
from app.ai.ollama_provider import generate_ollama_response
from app.ai.prompts import MODULE_SYSTEM_PROMPTS
from app.ai.provider import call_ai_provider
from app.ai.response_validator import validate_assistant_response
from app.core.config import get_settings
from app.core.security import mask_sensitive_summary
from app.models.models import AppSetting

logger = logging.getLogger(__name__)


def get_runtime_ai_settings(db: Session) -> dict[str, Any]:
    s = get_settings()
    rows = {
        r.key: r.value
        for r in db.query(AppSetting)
        .filter(AppSetting.key.in_(("ai_provider", "ai_model", "ai_base_url", "ai_allow_pii")))
        .all()
    }
    provider = (rows.get("ai_provider") or s.ai_provider or "none").lower()
    if provider == "gemini":
        provider = "google_ai_studio"
    model = rows.get("ai_model") or s.ai_model or ("gemini-2.5-flash" if provider == "google_ai_studio" else "")
    base_url = rows.get("ai_base_url") or s.ai_base_url or ""
    allow_pii = rows.get("ai_allow_pii", str(s.ai_allow_pii)).lower() == "true"
    api_key, key_source = get_effective_api_key(provider)
    return {
        "ai_provider": provider,
        "ai_model": model,
        "ai_base_url": base_url,
        "ai_allow_pii": allow_pii,
        "api_key_configured": bool(api_key),
        "api_key_source": key_source,
        "_api_key": api_key,
    }


def ask_module_assistant(
    db: Session,
    module: str,
    workspace_id: int,
    question: str,
    dataset_id: int | None = None,
    history: list[dict[str, str]] | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ctx = build_module_context(db, module=module, workspace_id=workspace_id, dataset_id=dataset_id, extra=extra)
    fallback = _deterministic_module_fallback(module, question, ctx)

    ai_cfg = get_runtime_ai_settings(db)
    provider = ai_cfg["ai_provider"]
    api_key = ai_cfg["_api_key"]
    s = get_settings()

    sys_prompt = MODULE_SYSTEM_PROMPTS.get(module, MODULE_SYSTEM_PROMPTS["analyst"])
    safe_ctx = mask_sensitive_summary(json.dumps(ctx, default=str))
    hist_text = ""
    if history:
        turns = [f"{h.get('role', 'user')}: {h.get('content', '')}" for h in history[-6:]]
        hist_text = "Recent conversation:\n" + "\n".join(turns) + "\n\n"

    user_prompt = f"Verified Module Context:\n{safe_ctx}\n\n{hist_text}User Request: {question}"

    # Direct Ollama mode (no API key required)
    if provider == "ollama":
        try:
            raw = generate_ollama_response(
                model=ai_cfg["ai_model"] or s.ollama_model,
                system_prompt=sys_prompt,
                user_prompt=user_prompt,
                base_url=ai_cfg["ai_base_url"] or s.ollama_base_url,
                expect_json=True,
            )
            return validate_assistant_response(module, raw, fallback, provider_used=f"ollama:{ai_cfg['ai_model'] or s.ollama_model}")
        except Exception as exc:
            logger.warning("Local Ollama failed (%s); falling back to Python analytical engine.", type(exc).__name__)
            fallback["limitations"].append("Local Ollama was unreachable; answered using Python analytical engine.")
            return fallback

    # Try configured cloud provider if key present
    cloud_error: AIProviderError | None = None
    if provider != "none" and api_key:
        try:
            raw = call_ai_provider(
                provider=provider,
                api_key=api_key,
                model=ai_cfg["ai_model"],
                base_url=ai_cfg["ai_base_url"],
                system_prompt=sys_prompt,
                user_prompt=user_prompt,
                expect_json=True,
            )
            return validate_assistant_response(module, raw, fallback, provider_used=provider)
        except AIProviderError as err:
            logger.warning("AI provider error [%s]: %s", err.error_code, err.message)
            cloud_error = err
        except Exception as exc:
            logger.warning("Unexpected cloud AI error (%s)", type(exc).__name__)
            cloud_error = AIProviderError("provider_error", f"Cloud AI error ({type(exc).__name__}).")

    # Resilient automatic fallback to local Ollama (llama3.2:latest) if enabled & running
    if s.ai_fallback_ollama and provider != "none":
        try:
            raw_ollama = generate_ollama_response(
                model=s.ollama_model,
                system_prompt=sys_prompt,
                user_prompt=user_prompt,
                base_url=s.ollama_base_url,
                expect_json=True,
            )
            validated = validate_assistant_response(module, raw_ollama, fallback, provider_used=f"ollama:{s.ollama_model}")
            if cloud_error:
                validated["ai_error"] = cloud_error.to_dict()
                validated["limitations"].append(f"Primary cloud AI unavailable ({cloud_error.error_code}); automatically served by local Ollama ({s.ollama_model}).")
            return validated
        except Exception:
            pass

    if cloud_error:
        fallback["ai_error"] = cloud_error.to_dict()
        fallback["limitations"].append(cloud_error.message)
    return fallback


def _deterministic_module_fallback(module: str, question: str, ctx: dict[str, Any]) -> dict[str, Any]:
    if module == "analyst":
        return _deterministic_analytical_answer(question, ctx)

    if module == "forecasting":
        elig = ctx.get("forecast_eligibility") or {}
        fc = ctx.get("latest_forecast")
        if not elig.get("eligible"):
            return {
                "answer": elig.get("reason") or "Time-series forecasting is unavailable for this dataset.",
                "evidence": [f"Observation count: {elig.get('observation_count', 0)}"],
                "recommendations": ["Upload a dataset with a date column and at least 7 dated observations."],
                "limitations": ["Insufficient time-series history."],
                "provider_used": "local_analytical_engine",
            }
        targets = [t["column_name"] for t in elig.get("target_metrics", [])]
        if not fc:
            return {
                "answer": f"This dataset is eligible for {elig.get('detected_frequency', '').lower()} forecasting across {elig.get('observation_count')} periods. Recommended targets: {', '.join(targets[:4])}. Run a 30-day forecast to inspect backtested accuracy.",
                "evidence": [f"Detected frequency: {elig.get('detected_frequency')}", f"Eligible targets: {', '.join(targets[:5])}"],
                "recommendations": [f"Start with target '{targets[0]}' and a 30-day horizon." if targets else "Select a numeric metric."],
                "limitations": ["No forecast run has been executed yet for this dataset."],
                "provider_used": "local_analytical_engine",
            }
        best_m = next((m for m in fc.get("model_comparisons", []) if m.get("is_best")), None)
        mape_note = f", MAPE {best_m['mape']}%" if best_m and best_m.get("mape") is not None else ""
        return {
            "answer": f"{fc.get('explanation', '')}\n\nAccuracy summary: {fc.get('best_model')} achieved RMSE {best_m.get('rmse') if best_m else 'N/A'}{mape_note} on chronological holdout.",
            "evidence": [fc.get("eligibility_notes", ""), f"Best model: {fc.get('best_model')}"],
            "recommendations": [
                "Use the upper/lower prediction interval bands for conservative vs aggressive budget planning.",
                "Distinguish this statistical forecast from hypothetical budget simulations in Scenario Simulator.",
            ],
            "limitations": ["Statistical forecasts assume recent historical patterns persist without sudden external shocks."],
            "provider_used": "local_analytical_engine",
        }

    if module == "campaigns":
        camps = ctx.get("campaigns", [])
        if not camps:
            return {
                "answer": "No campaign-level metrics are mapped in the active dataset.",
                "evidence": [],
                "recommendations": ["Map campaign_name, spend, clicks, conversions, and revenue in Universal Data Lab."],
                "limitations": ["Missing campaign columns."],
                "provider_used": "local_analytical_engine",
            }
        by_roas = [c for c in camps if "roas" in c and c.get("spend", 0) > 0]
        best = max(by_roas, key=lambda x: x["roas"]) if by_roas else camps[0]
        under = [c for c in camps if (c.get("spend", 0) > 0 and c.get("roas", 99) < 1.2) or (c.get("spend", 0) > 0 and c.get("conversions", 1) == 0)]
        ans = f"Top performer: **{best['name']}** ({best.get('roas', 'N/A')}x ROAS, spend {best.get('spend', 'N/A')}, revenue {best.get('revenue', 'N/A')})."
        if under:
            ans += f" Underperformer(s) needing review: {', '.join(u['name'] for u in under[:3])}."
        return {
            "answer": ans,
            "evidence": [f"{c['name']}: spend={c.get('spend', 'N/A')}, conv={c.get('conversions', 'N/A')}, roas={c.get('roas', 'N/A')}" for c in camps[:4]],
            "recommendations": [
                f"Test a cautious 15% budget increase on '{best['name']}' while monitoring marginal CPA.",
                *(
                    [f"Audit '{under[0]['name']}' for audience fatigue, keyword waste, or landing-page conversion friction."]
                    if under
                    else []
                ),
            ],
            "limitations": ["Recommendations are observational; MarketingFlow AI never alters external ad budgets automatically."],
            "proposed_task": {
                "title": f"Optimize campaign '{under[0]['name'] if under else best['name']}'",
                "description": ans,
                "priority": "high" if under else "medium",
            },
            "provider_used": "local_analytical_engine",
        }

    if module == "automation":
        q = question.lower()
        score_match = re.search(r"(\d{2,3})", q)
        threshold = int(score_match.group(1)) if score_match else 80
        if "roas" in q:
            proposal = {
                "name": "Low ROAS Guardrail Alert",
                "description": "Flags campaigns when ROAS drops below target.",
                "trigger_type": "roas_below_target",
                "conditions": [{"field": "roas", "operator": "lt", "value": 1.5}],
                "actions": [{"type": "create_alert", "config": {"priority": "high"}}],
                "require_approval": True,
                "logic_explanation": "Evaluates campaigns and creates a high-priority review alert when ROAS < 1.5.",
                "missing_conditions": ["Consider adding a minimum spend threshold (e.g. spend > 10000) to avoid noise on low-volume tests."],
                "conflict_warnings": [],
                "safeguards": ["Human approval required; never pauses external ad campaigns automatically."],
            }
        elif "overdue" in q or "24 hour" in q or "no follow-up" in q:
            proposal = {
                "name": "Overdue Lead Follow-Up Draft",
                "description": "Prepares personalized follow-up email drafts for overdue leads.",
                "trigger_type": "follow_up_overdue",
                "conditions": [{"field": "score", "operator": "gte", "value": 60}],
                "actions": [{"type": "assign_priority", "config": {"priority": "high"}}, {"type": "generate_email_draft", "config": {"channel": "email"}}],
                "require_approval": True,
                "logic_explanation": "Identifies overdue leads scoring >= 60, assigns high priority, and queues an email draft for approval.",
                "missing_conditions": ["Verify email consent before sending external follow-ups."],
                "conflict_warnings": [],
                "safeguards": ["Approval gate enabled on all generated email drafts."],
            }
        else:
            proposal = {
                "name": f"High-Score Lead Follow-Up (Score > {threshold})",
                "description": question[:160],
                "trigger_type": "lead_score_threshold",
                "conditions": [{"field": "score", "operator": "gt", "value": threshold}],
                "actions": [
                    {"type": "assign_priority", "config": {"priority": "high"}},
                    {"type": "create_task", "config": {"priority": "high"}},
                    {"type": "generate_email_draft", "config": {"channel": "email"}},
                ],
                "require_approval": True,
                "logic_explanation": f"When leads exceed score {threshold}, assigns high priority, creates a follow-up task, and prepares a personalized email draft.",
                "missing_conditions": ["Verify email consent status for external communication."],
                "conflict_warnings": [],
                "safeguards": ["Requires explicit user approval before enabling or sending external drafts."],
            }
        return {
            "answer": f"Proposed workflow **{proposal['name']}**: {proposal['logic_explanation']}",
            "evidence": [f"Trigger: {proposal['trigger_type']}", f"Actions: {', '.join(a['type'] for a in proposal['actions'])}"],
            "recommendations": proposal["missing_conditions"] + proposal["safeguards"],
            "limitations": ["AI only proposes workflow configurations; review, test (dry-run), and approve before activating."],
            "proposed_workflow": proposal,
            "provider_used": "local_analytical_engine",
        }

    if module == "lead_rescue":
        leads = ctx.get("top_rescue_leads", [])
        if not leads:
            return {
                "answer": "No rescue-flagged leads found in the active dataset.",
                "evidence": [],
                "recommendations": ["Select a CRM/Lead dataset with lead status or follow-up dates."],
                "limitations": ["Requires lead-level fields."],
                "provider_used": "local_analytical_engine",
            }
        top3 = leads[:3]
        lines = [f"1. **{l['name']}** ({l.get('tier')}, score {l.get('score')}) — {l.get('rescue_reason')}" for l in top3]
        return {
            "answer": "Prioritize contacting these leads first:\n\n" + "\n".join(lines),
            "evidence": [f"{l['name']} | stage={l.get('status')} | follow_up={l.get('follow_up_date') or 'None'}" for l in top3],
            "recommendations": [
                "Use 'Draft Email' or 'Draft WhatsApp' on the top card and create a follow-up task.",
                "Mark leads as Contacted, Converted, or Not Interested after outreach to keep the rescue queue clean.",
            ],
            "limitations": ["Prioritization reflects dataset scores, overdue dates, and stage signals."],
            "provider_used": "local_analytical_engine",
        }

    if module == "communication":
        cs = ctx.get("communication_summary") or {}
        if not cs.get("total_contacts"):
            return {
                "answer": "No customer contacts are imported in this workspace yet. Import contacts from Universal Data Lab first.",
                "evidence": [],
                "recommendations": ["Open the Customer Contacts tab and import a CSV/Excel customer dataset."],
                "limitations": ["0 contacts in workspace."],
                "provider_used": "local_analytical_engine",
            }
        top_loc = max(cs.get("top_locations", {}).items(), key=lambda x: x[1])[0] if cs.get("top_locations") else ""
        top_int = max(cs.get("top_interests", {}).items(), key=lambda x: x[1])[0] if cs.get("top_interests") else "our solutions"
        elig_email = cs.get("email_eligible", 0)
        elig_wa = cs.get("whatsapp_eligible", 0)
        rec_channel = "email" if elig_email >= elig_wa else "whatsapp"
        elig_count = elig_email if rec_channel == "email" else elig_wa
        sample = (cs.get("sample_eligible_profiles") or [{}])[0]
        sname = sample.get("first_name") or "there"
        scomp = sample.get("company_name")
        wa_msg = (
            f"Hi {sname}, thank you for your interest in {sample.get('interest') or top_int}. "
            + (f"I wanted to check whether you need any additional information for {scomp}. " if scomp else "")
            + "Would you be available for a short discussion?"
        )
        strat = {
            "recommended_segment": f"{'Interested leads in ' + top_loc if top_loc else 'Eligible consented contacts'} ({top_int})",
            "recommended_channel": rec_channel,
            "recommended_message_type": "follow_up",
            "recommended_tone": "professional_b2b",
            "suggested_subject": f"Following up on your {top_int} enquiry",
            "suggested_whatsapp_message": wa_msg,
            "recommended_cta": "Reply to schedule a short discussion this week",
            "reasons": [
                f"{elig_count} contact(s) have verified {rec_channel} opt-in consent and are not suppressed.",
                f"Top recurring product interest in workspace is '{top_int}'.",
            ],
            "estimated_eligible_count": elig_count,
        }
        return {
            "answer": (
                f"Recommended strategy: Target **{strat['recommended_segment']}** via **{rec_channel.upper()}** "
                f"using a **Follow-up** message ({elig_count} eligible opted-in contact(s))."
            ),
            "evidence": strat["reasons"],
            "recommendations": [
                "Review individualized message previews and send a test email before approving bulk dispatch.",
                "Do not infer send-time optimality without historical engagement timestamps.",
            ],
            "limitations": ["Only contacts with explicit channel consent and non-suppressed addresses are counted."],
            "strategy_recommendation": strat,
            "provider_used": "local_analytical_engine",
        }

    return {
        "answer": "Analytical context loaded.",
        "evidence": [],
        "recommendations": [],
        "limitations": [],
        "provider_used": "local_analytical_engine",
    }
