from __future__ import annotations

import csv
from datetime import datetime, timezone
import io
import json
from typing import Any
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.settings import get_effective_ai_config
from app.communication.ai_personalizer import (
    EMAIL_CAMPAIGN_TYPES,
    _text_to_clean_html,
    generate_personalized_email,
    generate_personalized_sms,
    render_whatsapp_template_message,
    rewrite_email_draft,
    run_content_quality_check,
)
from app.communication.automation_bridge import JOURNEY_PRESETS, run_communication_journey_workflow
from app.communication.campaign_service import (
    dispatch_approved_campaign,
    evaluate_contact_eligibility,
    filter_contacts_by_targeting,
    generate_campaign_drafts,
    get_workspace_provider_config,
    process_due_scheduled_campaigns,
)
from app.communication.contact_importer import (
    COMMUNICATION_TARGET_FIELDS,
    import_contacts_from_dataset,
    normalize_email,
    normalize_phone,
    preview_dataset_contacts,
)
from app.communication.gmail_oauth import (
    APPROVED_GMAIL_ACCOUNTS,
    build_gmail_auth_url,
    complete_gmail_oauth_callback,
    disconnect_gmail_account,
    serialize_gmail_accounts,
    verify_gmail_account,
)
from app.communication.gmail_sender import (
    sanitize_email_html,
    send_email_via_approved_gmail,
    send_email_via_gmail_api,
    validate_approved_gmail_sender_ready,
)
from app.communication.gmail_smtp import (
    remove_gmail_smtp_credentials,
    save_gmail_smtp_credentials,
    test_gmail_smtp_connection,
)
from app.communication.manual_recipients import parse_manual_email_input, preview_and_upsert_manual_recipients
from app.communication.providers import (
    get_email_provider,
    get_sms_provider_status,
    get_whatsapp_provider_status,
    send_sms_via_provider,
)
from app.core.config import get_settings
from app.database.session import get_db
from app.models.models import (
    AutomationWorkflow,
    CampaignRecipient,
    CommunicationAuditLog,
    CommunicationCampaign,
    CommunicationProviderConfig,
    ConsentRecord,
    CustomerContact,
    Dataset,
    MessageDeliveryEvent,
    SuppressionEntry,
    Workspace,
)

router = APIRouter(prefix="/api/communication", tags=["Personalized Communication"])


# ==============================================================================
# REQUEST SCHEMAS
# ==============================================================================

class ContactPreviewRequest(BaseModel):
    dataset_id: int
    column_overrides: dict[str, str | None] = Field(default_factory=dict)
    limit: int = Field(default=100, ge=1, le=500)


class ContactImportRequest(BaseModel):
    dataset_id: int
    column_overrides: dict[str, str | None] = Field(default_factory=dict)
    default_email_consent: str = Field(default="unknown")  # unknown, opted_in, opted_out
    default_sms_consent: str = Field(default="unknown")
    default_whatsapp_consent: str = Field(default="unknown")
    consent_source: str = Field(default="dataset_import")
    jurisdiction: str = Field(default="IN_DPDP_TRAI")


class ConsentUpdateRequest(BaseModel):
    channel: str
    status: str  # opted_in, opted_out, unknown
    consent_source: str = "manual_update"
    jurisdiction: str = "IN_DPDP_TRAI"


class SuppressionCreateRequest(BaseModel):
    workspace_id: int
    channel: str = "email"
    value: str
    reason: str = "do_not_contact"
    notes: str = ""


class StandaloneGenerateRequest(BaseModel):
    workspace_id: int
    contact_id: int | None = None
    customer_override: dict[str, Any] = Field(default_factory=dict)
    campaign_type: str = "follow_up"
    message_category: str = "promotional"
    objective: str = ""
    product_info: str = ""
    main_offer: str = ""
    cta: str = ""
    brand_name: str = ""
    tone: str = "professional_b2b"
    important_details: str = ""
    use_ai_llm: bool = True


class TargetingPreviewRequest(BaseModel):
    workspace_id: int
    channel: str = "email"
    message_category: str = "promotional"
    targeting: dict[str, Any] = Field(default_factory=dict)


class CampaignCreateRequest(BaseModel):
    workspace_id: int
    dataset_id: int | None = None
    channel: str = "email"  # email, sms, whatsapp
    name: str = Field(..., min_length=1, max_length=200)
    campaign_type: str = "follow_up"
    message_category: str = "promotional"
    objective: str = ""
    product_info: str = ""
    main_offer: str = ""
    cta: str = ""
    brand_name: str = ""
    tone: str = "professional_b2b"
    important_details: str = ""
    targeting: dict[str, Any] = Field(default_factory=dict)
    dlt_template_id: str = ""
    whatsapp_template_name: str = ""
    sender_email: str = ""
    cc_emails: str = ""
    bcc_emails: str = ""
    recipient_source_mode: str = "dataset"
    selected_contact_ids: list[int] = Field(default_factory=list)
    use_ai_llm: bool = False


class ManualRecipientEntryRequest(BaseModel):
    workspace_id: int
    raw_emails: str
    full_name: str = ""
    company_name: str = ""
    product_interest: str = ""
    email_consent: str = "unknown"  # opted_in, unknown
    save_contacts: bool = True


class RewriteEmailRequest(BaseModel):
    workspace_id: int
    subject: str = ""
    body_text: str
    tone: str = "professional"
    instruction: str = "Improve clarity and polish while preserving all verified facts."


class DirectComposerRequest(BaseModel):
    workspace_id: int
    sender_email: str
    recipient_contact_ids: list[int] = Field(default_factory=list)
    to_emails: list[str] = Field(default_factory=list)
    cc_emails: str = ""
    bcc_emails: str = ""
    subject: str
    body_text: str
    body_html: str = ""
    campaign_name: str = "Direct Personalized Email"
    campaign_type: str = "custom"
    message_category: str = "promotional"
    tone: str = "professional"
    manual_email_consent: str = "unknown"
    confirm_send: bool = False
    save_draft_only: bool = False


class GmailTestSendRequest(BaseModel):
    workspace_id: int | None = None
    to_email: str
    subject: str = "MarketingFlow AI — Gmail SMTP Verification Test"
    body_text: str = "This is a real test email sent via Gmail SMTP (smtp.gmail.com:587 STARTTLS) from MarketingFlow AI."


class GmailSmtpConfigRequest(BaseModel):
    smtp_username: str = ""
    app_password: str = Field(..., min_length=16, max_length=32)
    display_name: str = ""


class RecipientEditRequest(BaseModel):
    subject: str | None = None
    body_text: str | None = None
    approval_status: str | None = None  # pending, approved, excluded


class BulkRecipientActionRequest(BaseModel):
    action: str  # approve_all_valid, exclude_selected, approve_selected, regenerate_selected
    recipient_ids: list[int] = Field(default_factory=list)


class CampaignApproveRequest(BaseModel):
    approved_by: str = "Marketing Lead"


class CampaignScheduleRequest(BaseModel):
    scheduled_at: str  # ISO datetime string


class TestEmailRequest(BaseModel):
    workspace_id: int
    to_email: str
    subject: str = "MarketingFlow AI — Test Personalized Email"
    body_text: str = "This is a test email from MarketingFlow AI Personalized Communication."
    body_html: str = ""


class TestSMSRequest(BaseModel):
    workspace_id: int
    to_phone: str
    body_text: str = "Test SMS from MarketingFlow AI."
    dlt_template_id: str = ""
    message_category: str = "transactional"


class ProviderSettingsUpdateRequest(BaseModel):
    workspace_id: int
    channel: str  # email, sms, whatsapp
    provider_name: str
    sender_name: str = ""
    sender_email: str = ""
    sender_phone: str = ""
    dlt_entity_id: str = ""
    dlt_header_id: str = ""
    whatsapp_phone_number_id: str = ""
    rate_limit_per_minute: int = Field(default=30, ge=1, le=600)
    frequency_cap_days: int = Field(default=7, ge=0, le=90)
    frequency_cap_max: int = Field(default=3, ge=0, le=50)
    compliance_region: str = "IN_DPDP_TRAI"


class JourneyPresetCreateRequest(BaseModel):
    workspace_id: int
    preset_key: str
    require_approval: bool = True


# ==============================================================================
# OVERVIEW & METADATA
# ==============================================================================

@router.get("/meta")
def get_communication_meta() -> dict[str, Any]:
    return {
        "campaign_types": [{"key": k, **v} for k, v in EMAIL_CAMPAIGN_TYPES.items()],
        "tones": ["formal", "friendly", "professional_b2b", "promotional", "concise", "follow_up", "custom"],
        "target_fields": COMMUNICATION_TARGET_FIELDS,
        "journey_presets": [{"key": k, **v} for k, v in JOURNEY_PRESETS.items()],
    }


@router.get("/overview")
def get_communication_overview(workspace_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    total_contacts = db.query(CustomerContact).filter(CustomerContact.workspace_id == workspace_id).count()
    valid_emails = db.query(CustomerContact).filter(CustomerContact.workspace_id == workspace_id, CustomerContact.is_valid_email.is_(True)).count()
    valid_phones = db.query(CustomerContact).filter(CustomerContact.workspace_id == workspace_id, CustomerContact.is_valid_phone.is_(True)).count()
    opted_in_email = db.query(ConsentRecord).filter(ConsentRecord.workspace_id == workspace_id, ConsentRecord.channel == "email", ConsentRecord.status == "opted_in").count()
    suppressed_count = db.query(SuppressionEntry).filter(SuppressionEntry.workspace_id == workspace_id).count()
    campaigns = db.query(CommunicationCampaign).filter(CommunicationCampaign.workspace_id == workspace_id).order_by(CommunicationCampaign.created_at.desc()).all()
    sent_total = db.query(CampaignRecipient).filter(CampaignRecipient.workspace_id == workspace_id, CampaignRecipient.delivery_status.in_(["sent", "accepted_by_provider", "accepted_by_gmail", "accepted_by_smtp", "delivered"])).count()
    simulated_total = db.query(CampaignRecipient).filter(CampaignRecipient.workspace_id == workspace_id, CampaignRecipient.delivery_status == "simulated").count()

    email_cfg = get_workspace_provider_config(db, workspace_id, "email")
    email_prov = get_email_provider(email_cfg.provider_name if email_cfg else None)
    email_ok, email_detail = email_prov.is_configured()
    sms_stat = get_sms_provider_status(
        get_workspace_provider_config(db, workspace_id, "sms").provider_name if get_workspace_provider_config(db, workspace_id, "sms") else None
    )
    wa_stat = get_whatsapp_provider_status(
        get_workspace_provider_config(db, workspace_id, "whatsapp").whatsapp_phone_number_id if get_workspace_provider_config(db, workspace_id, "whatsapp") else ""
    )

    return {
        "total_contacts": total_contacts,
        "valid_emails": valid_emails,
        "valid_phones": valid_phones,
        "email_opted_in": opted_in_email,
        "suppressed_count": suppressed_count,
        "campaigns_count": len(campaigns),
        "real_messages_sent": sent_total,
        "simulated_messages": simulated_total,
        "providers": {
            "email": {"provider": email_prov.name, "configured": email_ok, "details": email_detail},
            "sms": sms_stat,
            "whatsapp": wa_stat,
        },
        "recent_campaigns": [
            {
                "id": c.id,
                "name": c.name,
                "channel": c.channel,
                "campaign_type": c.campaign_type,
                "status": c.status,
                "provider_used": c.provider_used,
                "created_at": c.created_at.isoformat(),
            }
            for c in campaigns[:5]
        ],
    }


# ==============================================================================
# CUSTOMER CONTACTS, IMPORT, CONSENT & SUPPRESSION
# ==============================================================================

@router.post("/contacts/preview-dataset")
def preview_contacts_endpoint(payload: ContactPreviewRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return preview_dataset_contacts(db, ds, column_overrides=payload.column_overrides, limit=payload.limit)


@router.post("/contacts/import")
def import_contacts_endpoint(payload: ContactImportRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return import_contacts_from_dataset(
        db=db,
        dataset=ds,
        column_overrides=payload.column_overrides,
        default_email_consent=payload.default_email_consent,
        default_sms_consent=payload.default_sms_consent,
        default_whatsapp_consent=payload.default_whatsapp_consent,
        consent_source=payload.consent_source,
        jurisdiction=payload.jurisdiction,
    )


@router.get("/contacts")
def list_contacts(
    workspace_id: int,
    search: str = "",
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    q = db.query(CustomerContact).filter(CustomerContact.workspace_id == workspace_id)
    if search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(
            (CustomerContact.full_name.ilike(like))
            | (CustomerContact.email.ilike(like))
            | (CustomerContact.company_name.ilike(like))
            | (CustomerContact.location.ilike(like))
            | (CustomerContact.product_interest.ilike(like))
        )
    contacts = q.order_by(CustomerContact.id.desc()).limit(limit).all()

    out = []
    for c in contacts:
        consents = {cr.channel: cr.status for cr in c.consents}
        e_ok, e_reason = evaluate_contact_eligibility(db, workspace_id, c, "email", "promotional", 0, 0)
        s_ok, s_reason = evaluate_contact_eligibility(db, workspace_id, c, "sms", "promotional", 0, 0)
        w_ok, w_reason = evaluate_contact_eligibility(db, workspace_id, c, "whatsapp", "promotional", 0, 0)
        out.append(
            {
                "id": c.id,
                "external_customer_id": c.external_customer_id,
                "full_name": c.full_name,
                "first_name": c.first_name,
                "email": c.email,
                "is_valid_email": c.is_valid_email,
                "phone": c.phone,
                "normalized_phone": c.normalized_phone,
                "is_valid_phone": c.is_valid_phone,
                "company_name": c.company_name,
                "location": c.location,
                "product_interest": c.product_interest,
                "purchase_history": c.purchase_history,
                "customer_category": c.customer_category,
                "lead_status": c.lead_status,
                "previous_interactions": c.previous_interactions,
                "last_purchase_date": c.last_purchase_date,
                "follow_up_date": c.follow_up_date,
                "lead_score": c.lead_score,
                "consents": consents,
                "eligibility": {
                    "email": {"eligible": e_ok, "reason": e_reason},
                    "sms": {"eligible": s_ok, "reason": s_reason},
                    "whatsapp": {"eligible": w_ok, "reason": w_reason},
                },
            }
        )
    return out


@router.put("/contacts/{contact_id}/consent")
def update_contact_consent(
    contact_id: int, payload: ConsentUpdateRequest, db: Session = Depends(get_db)
) -> dict[str, str]:
    c = db.query(CustomerContact).filter(CustomerContact.id == contact_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Contact not found.")
    rec = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.contact_id == contact_id, ConsentRecord.channel == payload.channel)
        .first()
    )
    now_iso = datetime.now(timezone.utc).isoformat()
    if rec:
        rec.status = payload.status
        rec.consent_source = payload.consent_source
        rec.consent_timestamp = now_iso
        rec.jurisdiction = payload.jurisdiction
    else:
        db.add(
            ConsentRecord(
                workspace_id=c.workspace_id,
                contact_id=c.id,
                channel=payload.channel,
                status=payload.status,
                consent_source=payload.consent_source,
                consent_timestamp=now_iso,
                jurisdiction=payload.jurisdiction,
            )
        )
    if payload.status == "opted_out":
        val = c.normalized_email if payload.channel == "email" else c.normalized_phone
        if val:
            exists = (
                db.query(SuppressionEntry)
                .filter(
                    SuppressionEntry.workspace_id == c.workspace_id,
                    SuppressionEntry.channel == payload.channel,
                    SuppressionEntry.normalized_value == val,
                )
                .first()
            )
            if not exists:
                db.add(
                    SuppressionEntry(
                        workspace_id=c.workspace_id,
                        channel=payload.channel,
                        normalized_value=val,
                        reason="opted_out",
                    )
                )
    db.add(
        CommunicationAuditLog(
            workspace_id=c.workspace_id,
            action="consent_updated",
            target_type="contact",
            target_id=str(c.id),
            summary=f"Updated {payload.channel} consent to '{payload.status}' for {c.full_name or c.email}.",
        )
    )
    db.commit()
    return {"message": "Consent updated."}


@router.delete("/contacts/{contact_id}")
def delete_contact(contact_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    c = db.query(CustomerContact).filter(CustomerContact.id == contact_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Contact not found.")
    ws_id = c.workspace_id
    label = c.email or c.full_name or str(c.id)
    db.delete(c)
    db.add(
        CommunicationAuditLog(
            workspace_id=ws_id,
            action="contact_deleted",
            target_type="contact",
            target_id=str(contact_id),
            summary=f"Deleted contact record '{label}' (privacy erasure).",
        )
    )
    db.commit()
    return {"message": "Contact deleted."}


@router.get("/suppression")
def list_suppression(workspace_id: int, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = (
        db.query(SuppressionEntry)
        .filter(SuppressionEntry.workspace_id == workspace_id)
        .order_by(SuppressionEntry.created_at.desc())
        .all()
    )
    return [
        {
            "id": s.id,
            "channel": s.channel,
            "normalized_value": s.normalized_value,
            "reason": s.reason,
            "notes": s.notes,
            "created_at": s.created_at.isoformat(),
        }
        for s in rows
    ]


@router.post("/suppression", status_code=status.HTTP_201_CREATED)
def add_suppression(payload: SuppressionCreateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    val = payload.value.strip().lower()
    if payload.channel != "email":
        _, norm_p, ok_p = normalize_phone(payload.value)
        if ok_p:
            val = norm_p
    else:
        norm_e, ok_e = normalize_email(payload.value)
        if ok_e:
            val = norm_e

    existing = (
        db.query(SuppressionEntry)
        .filter(
            SuppressionEntry.workspace_id == payload.workspace_id,
            SuppressionEntry.channel == payload.channel,
            SuppressionEntry.normalized_value == val,
        )
        .first()
    )
    if existing:
        return {"id": existing.id, "normalized_value": existing.normalized_value, "message": "Already suppressed."}

    entry = SuppressionEntry(
        workspace_id=payload.workspace_id,
        channel=payload.channel,
        normalized_value=val,
        reason=payload.reason,
        notes=payload.notes,
    )
    db.add(entry)
    db.add(
        CommunicationAuditLog(
            workspace_id=payload.workspace_id,
            action="suppression_added",
            target_type="suppression",
            target_id=val,
            summary=f"Suppressed '{val}' on channel '{payload.channel}' ({payload.reason}).",
        )
    )
    db.commit()
    db.refresh(entry)
    return {"id": entry.id, "normalized_value": entry.normalized_value, "channel": entry.channel, "reason": entry.reason}


@router.delete("/suppression/{entry_id}")
def remove_suppression(entry_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    entry = db.query(SuppressionEntry).filter(SuppressionEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Suppression entry not found.")
    db.delete(entry)
    db.commit()
    return {"message": "Suppression entry removed."}


@router.get("/audit-logs")
def list_audit_logs(workspace_id: int, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = (
        db.query(CommunicationAuditLog)
        .filter(CommunicationAuditLog.workspace_id == workspace_id)
        .order_by(CommunicationAuditLog.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": r.id,
            "action": r.action,
            "actor": r.actor,
            "target_type": r.target_type,
            "target_id": r.target_id,
            "summary": r.summary,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


# ==============================================================================
# AI PERSONALIZATION & TARGETING PREVIEW
# ==============================================================================

@router.post("/ai/generate-email")
def ai_generate_email_endpoint(payload: StandaloneGenerateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    cust: dict[str, Any] = dict(payload.customer_override)
    if payload.contact_id:
        c = db.query(CustomerContact).filter(
            CustomerContact.id == payload.contact_id,
            CustomerContact.workspace_id == payload.workspace_id,
        ).first()
        if not c:
            raise HTTPException(status_code=404, detail="Contact not found in workspace.")
        cust = {
            "first_name": c.first_name,
            "full_name": c.full_name,
            "company_name": c.company_name,
            "location": c.location,
            "product_interest": c.product_interest,
            "previous_interactions": c.previous_interactions,
            "lead_status": c.lead_status,
            "purchase_history": c.purchase_history,
            "last_purchase_date": c.last_purchase_date,
            "email": c.normalized_email or c.email,
        }

    ai_cfg = get_effective_ai_config(db)
    return generate_personalized_email(cust, payload.model_dump(), ai_cfg)


@router.post("/ai/generate-sms")
def ai_generate_sms_endpoint(payload: StandaloneGenerateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    cust: dict[str, Any] = dict(payload.customer_override)
    if payload.contact_id:
        c = db.query(CustomerContact).filter(
            CustomerContact.id == payload.contact_id,
            CustomerContact.workspace_id == payload.workspace_id,
        ).first()
        if not c:
            raise HTTPException(status_code=404, detail="Contact not found in workspace.")
        cust = {
            "first_name": c.first_name,
            "full_name": c.full_name,
            "product_interest": c.product_interest,
        }
    return generate_personalized_sms(cust, payload.model_dump())


@router.post("/targeting/preview")
def preview_targeting(payload: TargetingPreviewRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    matched = filter_contacts_by_targeting(db, payload.workspace_id, payload.targeting)
    prov_cfg = get_workspace_provider_config(db, payload.workspace_id, payload.channel)
    settings = get_settings()
    freq_days = prov_cfg.frequency_cap_days if prov_cfg else settings.comm_frequency_cap_days
    freq_max = prov_cfg.frequency_cap_max if prov_cfg else settings.comm_frequency_cap_max

    eligible_list = []
    excluded_counts: dict[str, int] = {}
    for c in matched:
        ok, reason = evaluate_contact_eligibility(
            db, payload.workspace_id, c, payload.channel, payload.message_category, freq_days, freq_max
        )
        if ok:
            eligible_list.append(
                {
                    "id": c.id,
                    "full_name": c.full_name,
                    "email": c.email,
                    "phone": c.phone,
                    "company_name": c.company_name,
                    "location": c.location,
                    "product_interest": c.product_interest,
                    "lead_status": c.lead_status,
                }
            )
        else:
            excluded_counts[reason] = excluded_counts.get(reason, 0) + 1

    return {
        "total_matched": len(matched),
        "eligible_count": len(eligible_list),
        "excluded_breakdown": excluded_counts,
        "sample_eligible": eligible_list[:50],
    }


# ==============================================================================
# CAMPAIGNS (EMAIL, SMS, WHATSAPP)
# ==============================================================================

def _campaign_summary(c: CommunicationCampaign, db: Session) -> dict[str, Any]:
    recs = db.query(CampaignRecipient).filter(CampaignRecipient.campaign_id == c.id).all()
    counts: dict[str, int] = {}
    for r in recs:
        counts[r.delivery_status] = counts.get(r.delivery_status, 0) + 1
    return {
        "id": c.id,
        "workspace_id": c.workspace_id,
        "dataset_id": c.dataset_id,
        "channel": c.channel,
        "name": c.name,
        "campaign_type": c.campaign_type,
        "message_category": c.message_category,
        "objective": c.objective,
        "product_info": c.product_info,
        "main_offer": c.main_offer,
        "cta": c.cta,
        "brand_name": c.brand_name,
        "tone": c.tone,
        "important_details": c.important_details,
        "targeting": json.loads(c.target_segment_json or "{}"),
        "dlt_template_id": c.dlt_template_id,
        "whatsapp_template_name": c.whatsapp_template_name,
        "status": c.status,
        "scheduled_at": c.scheduled_at.isoformat() if c.scheduled_at else None,
        "approved_by": c.approved_by,
        "approved_at": c.approved_at.isoformat() if c.approved_at else None,
        "provider_used": c.provider_used,
        "sender_email": c.sender_email,
        "cc_emails": c.cc_emails,
        "bcc_emails": c.bcc_emails,
        "recipient_source_mode": c.recipient_source_mode,
        "recipient_count": len(recs),
        "valid_count": sum(1 for r in recs if r.validation_status == "valid"),
        "approved_count": sum(1 for r in recs if r.approval_status == "approved"),
        "status_breakdown": counts,
        "created_at": c.created_at.isoformat(),
    }


@router.get("/campaigns")
def list_campaigns(workspace_id: int, channel: str | None = None, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    q = db.query(CommunicationCampaign).filter(CommunicationCampaign.workspace_id == workspace_id)
    if channel:
        q = q.filter(CommunicationCampaign.channel == channel)
    rows = q.order_by(CommunicationCampaign.created_at.desc()).all()
    return [_campaign_summary(c, db) for c in rows]


@router.post("/campaigns", status_code=status.HTTP_201_CREATED)
def create_campaign(payload: CampaignCreateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    ws = db.query(Workspace).filter(Workspace.id == payload.workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")

    if payload.sender_email and payload.sender_email.strip().lower() not in APPROVED_GMAIL_ACCOUNTS:
        raise HTTPException(status_code=400, detail=f"Sender '{payload.sender_email}' is not in the approved Gmail accounts.")

    camp = CommunicationCampaign(
        workspace_id=payload.workspace_id,
        dataset_id=payload.dataset_id,
        channel=payload.channel,
        name=payload.name.strip(),
        campaign_type=payload.campaign_type,
        message_category=payload.message_category,
        objective=payload.objective,
        product_info=payload.product_info,
        main_offer=payload.main_offer,
        cta=payload.cta,
        brand_name=payload.brand_name,
        tone=payload.tone,
        important_details=payload.important_details,
        target_segment_json=json.dumps(payload.targeting),
        dlt_template_id=payload.dlt_template_id,
        whatsapp_template_name=payload.whatsapp_template_name,
        sender_email=payload.sender_email.strip().lower(),
        cc_emails=payload.cc_emails.strip(),
        bcc_emails=payload.bcc_emails.strip(),
        recipient_source_mode=payload.recipient_source_mode,
        status="draft",
    )
    db.add(camp)
    db.commit()
    db.refresh(camp)
    generate_campaign_drafts(
        db,
        camp,
        contact_ids=payload.selected_contact_ids or None,
        use_ai_llm=payload.use_ai_llm,
    )
    db.refresh(camp)
    return _campaign_summary(camp, db)


@router.get("/campaigns/{campaign_id}")
def get_campaign_detail(campaign_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    camp = db.query(CommunicationCampaign).filter(CommunicationCampaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    recs = (
        db.query(CampaignRecipient)
        .filter(CampaignRecipient.campaign_id == campaign_id)
        .order_by(CampaignRecipient.id.asc())
        .all()
    )
    return {
        **_campaign_summary(camp, db),
        "recipients": [
            {
                "id": r.id,
                "contact_id": r.contact_id,
                "recipient_name": r.recipient_name,
                "recipient_email": r.recipient_email,
                "recipient_phone": r.recipient_phone,
                "subject": r.subject,
                "subject_variants": json.loads(r.subject_variants_json or "[]"),
                "body_text": r.body_text,
                "body_html": r.body_html,
                "quality_score": r.quality_score,
                "quality_warnings": json.loads(r.quality_warnings_json or "[]"),
                "validation_status": r.validation_status,
                "approval_status": r.approval_status,
                "delivery_status": r.delivery_status,
                "provider_message_id": r.provider_message_id,
                "retry_count": r.retry_count,
                "error_message": r.error_message,
                "opens_count": r.opens_count,
                "clicks_count": r.clicks_count,
                "sent_at": r.sent_at.isoformat() if r.sent_at else None,
            }
            for r in recs
        ],
    }


@router.patch("/campaigns/{campaign_id}/recipients/{recipient_id}")
def edit_campaign_recipient(
    campaign_id: int,
    recipient_id: int,
    payload: RecipientEditRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rec = (
        db.query(CampaignRecipient)
        .filter(CampaignRecipient.id == recipient_id, CampaignRecipient.campaign_id == campaign_id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Campaign recipient not found.")
    camp = db.query(CommunicationCampaign).filter(CommunicationCampaign.id == campaign_id).first()
    if payload.subject is not None:
        rec.subject = payload.subject
    if payload.body_text is not None:
        rec.body_text = payload.body_text
    if payload.approval_status is not None:
        if payload.approval_status == "approved" and rec.validation_status != "valid":
            raise HTTPException(status_code=400, detail=f"Cannot approve invalid/ineligible recipient ({rec.validation_status}).")
        rec.approval_status = payload.approval_status

    if camp and camp.channel == "email":
        qc = run_content_quality_check(
            rec.recipient_name, rec.recipient_email, rec.subject, rec.body_text, camp.message_category, camp.main_offer
        )
        rec.quality_score = qc["quality_score"]
        rec.quality_warnings_json = json.dumps(qc["warnings"])

    db.commit()
    return {"id": rec.id, "approval_status": rec.approval_status, "quality_score": rec.quality_score}


@router.post("/campaigns/{campaign_id}/recipients/bulk")
def bulk_recipient_action(
    campaign_id: int, payload: BulkRecipientActionRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    camp = db.query(CommunicationCampaign).filter(CommunicationCampaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    if payload.action == "approve_all_valid":
        updated = (
            db.query(CampaignRecipient)
            .filter(
                CampaignRecipient.campaign_id == campaign_id,
                CampaignRecipient.validation_status == "valid",
                CampaignRecipient.approval_status != "excluded",
            )
            .update({"approval_status": "approved"}, synchronize_session=False)
        )
        db.commit()
        return {"updated": updated}

    if payload.action == "approve_selected":
        updated = (
            db.query(CampaignRecipient)
            .filter(
                CampaignRecipient.campaign_id == campaign_id,
                CampaignRecipient.id.in_(payload.recipient_ids),
                CampaignRecipient.validation_status == "valid",
            )
            .update({"approval_status": "approved"}, synchronize_session=False)
        )
        db.commit()
        return {"updated": updated}

    if payload.action == "exclude_selected":
        updated = (
            db.query(CampaignRecipient)
            .filter(CampaignRecipient.campaign_id == campaign_id, CampaignRecipient.id.in_(payload.recipient_ids))
            .update({"approval_status": "excluded"}, synchronize_session=False)
        )
        db.commit()
        return {"updated": updated}

    if payload.action == "regenerate_selected":
        recs = (
            db.query(CampaignRecipient)
            .filter(CampaignRecipient.campaign_id == campaign_id, CampaignRecipient.id.in_(payload.recipient_ids))
            .all()
        )
        ai_cfg = get_effective_ai_config(db)
        settings = get_settings()
        cfg = {
            "campaign_type": camp.campaign_type,
            "message_category": camp.message_category,
            "objective": camp.objective,
            "product_info": camp.product_info,
            "main_offer": camp.main_offer,
            "cta": camp.cta,
            "brand_name": camp.brand_name,
            "tone": camp.tone,
            "important_details": camp.important_details,
            "whatsapp_template_name": camp.whatsapp_template_name,
            "use_ai_llm": True,
        }
        for r in recs:
            c = db.query(CustomerContact).filter(CustomerContact.id == r.contact_id).first()
            if not c:
                continue
            c_dict = {
                "first_name": c.first_name,
                "full_name": c.full_name,
                "company_name": c.company_name,
                "location": c.location,
                "product_interest": c.product_interest,
                "previous_interactions": c.previous_interactions,
                "lead_status": c.lead_status,
                "purchase_history": c.purchase_history,
                "last_purchase_date": c.last_purchase_date,
                "email": c.normalized_email or c.email,
            }
            if camp.channel == "email":
                unsub_url = f"{settings.public_base_url}/api/communication/unsubscribe/{r.unsubscribe_token}"
                gen = generate_personalized_email(c_dict, cfg, ai_cfg, unsubscribe_url=unsub_url)
                r.subject = gen["subject"]
                r.body_text = gen["body_text"]
                r.body_html = gen["body_html"]
                r.quality_score = gen["quality_score"]
                r.quality_warnings_json = json.dumps(gen["quality_warnings"])
            elif camp.channel == "sms":
                r.body_text = generate_personalized_sms(c_dict, cfg)["body_text"]
            else:
                r.body_text = render_whatsapp_template_message(c_dict, cfg)["body_text"]
        db.commit()
        return {"regenerated": len(recs)}

    raise HTTPException(status_code=400, detail="Unsupported bulk action.")


@router.post("/campaigns/{campaign_id}/approve")
def approve_campaign(
    campaign_id: int, payload: CampaignApproveRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    camp = db.query(CommunicationCampaign).filter(CommunicationCampaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    approved_recs = (
        db.query(CampaignRecipient)
        .filter(
            CampaignRecipient.campaign_id == campaign_id,
            CampaignRecipient.approval_status == "approved",
            CampaignRecipient.validation_status == "valid",
        )
        .count()
    )
    if approved_recs == 0:
        raise HTTPException(status_code=400, detail="Approve at least one valid recipient before approving the campaign.")
    camp.approved_by = payload.approved_by
    camp.approved_at = datetime.now(timezone.utc)
    if camp.status in ("draft", "pending_approval"):
        camp.status = "approved"
    db.add(
        CommunicationAuditLog(
            workspace_id=camp.workspace_id,
            action="campaign_approved",
            actor=payload.approved_by,
            target_type="campaign",
            target_id=str(camp.id),
            summary=f"Approved campaign '{camp.name}' for {approved_recs} recipient(s).",
        )
    )
    db.commit()
    return _campaign_summary(camp, db)


@router.post("/campaigns/{campaign_id}/schedule")
def schedule_campaign(
    campaign_id: int, payload: CampaignScheduleRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    camp = db.query(CommunicationCampaign).filter(CommunicationCampaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    if not camp.approved_at:
        raise HTTPException(status_code=400, detail="Campaign must be approved before scheduling.")
    try:
        dt = datetime.fromisoformat(payload.scheduled_at.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid ISO datetime format for scheduled_at.") from exc

    camp.scheduled_at = dt
    camp.status = "scheduled"
    db.query(CampaignRecipient).filter(
        CampaignRecipient.campaign_id == campaign_id,
        CampaignRecipient.approval_status == "approved",
        CampaignRecipient.delivery_status.in_(["draft", "pending_approval"]),
    ).update({"delivery_status": "scheduled"}, synchronize_session=False)
    db.commit()
    return _campaign_summary(camp, db)


@router.post("/campaigns/{campaign_id}/send")
def send_campaign_now(campaign_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    camp = db.query(CommunicationCampaign).filter(CommunicationCampaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    try:
        return dispatch_approved_campaign(db, camp, only_failed_retry=False)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/campaigns/{campaign_id}/retry")
def retry_failed_recipients(campaign_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    camp = db.query(CommunicationCampaign).filter(CommunicationCampaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    try:
        return dispatch_approved_campaign(db, camp, only_failed_retry=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/campaigns/{campaign_id}/cancel")
def cancel_campaign(campaign_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    camp = db.query(CommunicationCampaign).filter(CommunicationCampaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    camp.status = "cancelled"
    db.query(CampaignRecipient).filter(
        CampaignRecipient.campaign_id == campaign_id,
        CampaignRecipient.delivery_status.in_(["draft", "pending_approval", "scheduled", "queued"]),
    ).update({"delivery_status": "cancelled"}, synchronize_session=False)
    db.commit()
    return _campaign_summary(camp, db)


@router.post("/scheduler/process")
def trigger_due_scheduled_campaigns(db: Session = Depends(get_db)) -> dict[str, int]:
    processed = process_due_scheduled_campaigns(db)
    return {"processed_campaigns": processed}


# ==============================================================================
# SETTINGS, TEST CONNECTION & TEST SEND
# ==============================================================================

@router.get("/settings")
def get_communication_settings(workspace_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    s = get_settings()
    email_cfg = get_workspace_provider_config(db, workspace_id, "email")
    sms_cfg = get_workspace_provider_config(db, workspace_id, "sms")
    wa_cfg = get_workspace_provider_config(db, workspace_id, "whatsapp")

    email_prov = get_email_provider(email_cfg.provider_name if email_cfg else s.email_provider)
    email_ok, email_detail = email_prov.is_configured()
    sms_stat = get_sms_provider_status(
        sms_cfg.provider_name if sms_cfg else s.sms_provider,
        sms_cfg.dlt_entity_id if sms_cfg else "",
        sms_cfg.dlt_header_id if sms_cfg else "",
    )
    wa_stat = get_whatsapp_provider_status(wa_cfg.whatsapp_phone_number_id if wa_cfg else "")

    return {
        "email": {
            "provider_name": email_cfg.provider_name if email_cfg else s.email_provider,
            "sender_name": (email_cfg.sender_name if email_cfg else "") or s.email_sender_name,
            "sender_email": (email_cfg.sender_email if email_cfg else "") or s.email_sender_address,
            "rate_limit_per_minute": email_cfg.rate_limit_per_minute if email_cfg else 30,
            "frequency_cap_days": email_cfg.frequency_cap_days if email_cfg else s.comm_frequency_cap_days,
            "frequency_cap_max": email_cfg.frequency_cap_max if email_cfg else s.comm_frequency_cap_max,
            "compliance_region": email_cfg.compliance_region if email_cfg else "IN_DPDP_TRAI",
            "configured": email_ok,
            "status_details": email_detail,
        },
        "sms": {
            "provider_name": sms_cfg.provider_name if sms_cfg else s.sms_provider,
            "sender_phone": sms_cfg.sender_phone if sms_cfg else s.twilio_from_number,
            "dlt_entity_id": (sms_cfg.dlt_entity_id if sms_cfg else "") or s.sms_dlt_entity_id,
            "dlt_header_id": (sms_cfg.dlt_header_id if sms_cfg else "") or s.sms_sender_id,
            "rate_limit_per_minute": sms_cfg.rate_limit_per_minute if sms_cfg else 30,
            **sms_stat,
        },
        "whatsapp": {
            "provider_name": wa_cfg.provider_name if wa_cfg else s.whatsapp_provider,
            "whatsapp_phone_number_id": (wa_cfg.whatsapp_phone_number_id if wa_cfg else "") or s.whatsapp_phone_number_id,
            **wa_stat,
        },
    }


@router.put("/settings")
def update_communication_settings(
    payload: ProviderSettingsUpdateRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    cfg = get_workspace_provider_config(db, payload.workspace_id, payload.channel)
    if not cfg:
        cfg = CommunicationProviderConfig(workspace_id=payload.workspace_id, channel=payload.channel)
        db.add(cfg)

    cfg.provider_name = payload.provider_name.lower()
    cfg.sender_name = payload.sender_name
    cfg.sender_email = payload.sender_email
    cfg.sender_phone = payload.sender_phone
    cfg.dlt_entity_id = payload.dlt_entity_id
    cfg.dlt_header_id = payload.dlt_header_id
    cfg.whatsapp_phone_number_id = payload.whatsapp_phone_number_id
    cfg.rate_limit_per_minute = payload.rate_limit_per_minute
    cfg.frequency_cap_days = payload.frequency_cap_days
    cfg.frequency_cap_max = payload.frequency_cap_max
    cfg.compliance_region = payload.compliance_region
    db.commit()
    return get_communication_settings(payload.workspace_id, db)


@router.post("/settings/test-connection")
def test_email_connection(workspace_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    cfg = get_workspace_provider_config(db, workspace_id, "email")
    prov = get_email_provider(cfg.provider_name if cfg else None)
    return prov.test_connection()


@router.post("/send-test-email")
def send_test_email(payload: TestEmailRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    norm_e, ok_e = normalize_email(payload.to_email)
    if not ok_e:
        raise HTTPException(status_code=400, detail="Invalid test recipient email address.")
    cfg = get_workspace_provider_config(db, payload.workspace_id, "email")
    s = get_settings()
    prov = get_email_provider(cfg.provider_name if cfg else None)
    sender_name = (cfg.sender_name if cfg and cfg.sender_name else s.email_sender_name)
    sender_email = (cfg.sender_email if cfg and cfg.sender_email else s.email_sender_address)
    res = prov.send_email(
        sender_name=sender_name,
        sender_email=sender_email,
        to_email=norm_e,
        subject=payload.subject,
        body_text=payload.body_text,
        body_html=payload.body_html or f"<p>{payload.body_text}</p>",
    )
    db.add(
        CommunicationAuditLog(
            workspace_id=payload.workspace_id,
            action="test_email_sent",
            target_type="email",
            target_id=norm_e,
            summary=f"Test email via {prov.name} -> {res.delivery_status} ({res.error_message or res.provider_message_id}).",
        )
    )
    db.commit()
    return res.to_dict()


@router.post("/send-test-sms")
def send_test_sms(payload: TestSMSRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    _, norm_p, ok_p = normalize_phone(payload.to_phone)
    if not ok_p:
        raise HTTPException(status_code=400, detail="Invalid mobile number.")
    cfg = get_workspace_provider_config(db, payload.workspace_id, "sms")
    s = get_settings()
    prov_name = cfg.provider_name if cfg else s.sms_provider
    res = send_sms_via_provider(
        provider_name=prov_name,
        to_phone=norm_p,
        body_text=payload.body_text,
        dlt_template_id=payload.dlt_template_id,
        dlt_entity_id=cfg.dlt_entity_id if cfg else "",
        sender_id=cfg.dlt_header_id if cfg else "",
        message_category=payload.message_category,
    )
    return res.to_dict()


# ==============================================================================
# WEBHOOKS, UNSUBSCRIBE & ANALYTICS
# ==============================================================================

@router.post("/webhooks/{provider}")
def ingest_provider_webhook(provider: str, payload: dict[str, Any], db: Session = Depends(get_db)) -> dict[str, Any]:
    """Handle delivery/bounce/open/click/unsubscribe provider webhook events."""
    msg_id = str(payload.get("message_id") or payload.get("MessageId") or payload.get("id") or "")
    event_type = str(payload.get("event") or payload.get("type") or "").lower()
    if not msg_id or not event_type:
        raise HTTPException(status_code=400, detail="Webhook payload requires message_id and event.")

    rec = db.query(CampaignRecipient).filter(CampaignRecipient.provider_message_id == msg_id).first()
    if not rec:
        return {"processed": False, "reason": "No matching recipient for provider_message_id."}

    if event_type in ("delivered", "email.delivered"):
        rec.delivery_status = "delivered"
        rec.delivered_at = datetime.now(timezone.utc)
    elif event_type in ("bounced", "bounce", "email.bounced"):
        rec.delivery_status = "bounced"
        if rec.recipient_email:
            exists = (
                db.query(SuppressionEntry)
                .filter(
                    SuppressionEntry.workspace_id == rec.workspace_id,
                    SuppressionEntry.channel == "email",
                    SuppressionEntry.normalized_value == rec.recipient_email,
                )
                .first()
            )
            if not exists:
                db.add(
                    SuppressionEntry(
                        workspace_id=rec.workspace_id,
                        channel="email",
                        normalized_value=rec.recipient_email,
                        reason="bounced",
                        source_campaign_id=rec.campaign_id,
                    )
                )
    elif event_type in ("opened", "open", "email.opened"):
        rec.opens_count += 1
    elif event_type in ("clicked", "click", "email.clicked"):
        rec.clicks_count += 1
    elif event_type in ("replied", "reply"):
        rec.replied = True
    elif event_type in ("unsubscribed", "unsubscribe"):
        _apply_unsubscribe(db, rec)

    db.add(
        MessageDeliveryEvent(
            workspace_id=rec.workspace_id,
            campaign_id=rec.campaign_id,
            recipient_id=rec.id,
            event_type=event_type,
            provider_event_id=str(payload.get("event_id", "")),
            details_json=json.dumps({"provider": provider, **payload}),
        )
    )
    db.commit()
    return {"processed": True, "recipient_id": rec.id, "delivery_status": rec.delivery_status}


def _apply_unsubscribe(db: Session, rec: CampaignRecipient) -> None:
    if rec.recipient_email:
        exists = (
            db.query(SuppressionEntry)
            .filter(
                SuppressionEntry.workspace_id == rec.workspace_id,
                SuppressionEntry.channel == "email",
                SuppressionEntry.normalized_value == rec.recipient_email,
            )
            .first()
        )
        if not exists:
            db.add(
                SuppressionEntry(
                    workspace_id=rec.workspace_id,
                    channel="email",
                    normalized_value=rec.recipient_email,
                    reason="unsubscribed",
                    source_campaign_id=rec.campaign_id,
                )
            )
    consent = (
        db.query(ConsentRecord)
        .filter(
            ConsentRecord.contact_id == rec.contact_id,
            ConsentRecord.channel == "email",
        )
        .first()
    )
    if consent:
        consent.status = "opted_out"
        consent.consent_timestamp = datetime.now(timezone.utc).isoformat()
        consent.consent_source = "unsubscribe_link"


@router.get("/unsubscribe/{token}", response_class=HTMLResponse)
def handle_unsubscribe_link(token: str, db: Session = Depends(get_db)) -> HTMLResponse:
    rec = db.query(CampaignRecipient).filter(CampaignRecipient.unsubscribe_token == token).first()
    if not rec:
        return HTMLResponse("<h3>Unsubscribe link invalid or expired.</h3>", status_code=404)
    _apply_unsubscribe(db, rec)
    db.add(
        MessageDeliveryEvent(
            workspace_id=rec.workspace_id,
            campaign_id=rec.campaign_id,
            recipient_id=rec.id,
            event_type="unsubscribed",
        )
    )
    db.add(
        CommunicationAuditLog(
            workspace_id=rec.workspace_id,
            action="recipient_unsubscribed",
            target_type="contact",
            target_id=str(rec.contact_id),
            summary=f"{rec.recipient_email} unsubscribed via campaign link.",
        )
    )
    db.commit()
    return HTMLResponse(
        "<div style='font-family:Inter,Arial,sans-serif;max-width:480px;margin:48px auto;padding:24px;border:1px solid #e2e8f0;border-radius:12px;'>"
        "<h2 style='margin-top:0;color:#0f172a;'>You have been unsubscribed</h2>"
        "<p style='color:#475569;font-size:14px;'>Your email address has been added to this workspace's suppression list and will no longer receive promotional emails.</p>"
        "</div>"
    )


@router.get("/analytics/{workspace_id}")
def get_communication_analytics(workspace_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    campaigns = (
        db.query(CommunicationCampaign)
        .filter(CommunicationCampaign.workspace_id == workspace_id)
        .order_by(CommunicationCampaign.created_at.desc())
        .all()
    )
    camp_rows = []
    totals = {
        "attempted": 0,
        "accepted_by_provider": 0,
        "delivered": 0,
        "bounced": 0,
        "failed": 0,
        "simulated": 0,
        "opens": 0,
        "clicks": 0,
        "unsubscribes": 0,
        "replies": 0,
        "conversions": 0,
    }

    for c in campaigns:
        recs = db.query(CampaignRecipient).filter(CampaignRecipient.campaign_id == c.id).all()
        unsub_events = (
            db.query(MessageDeliveryEvent)
            .filter(MessageDeliveryEvent.campaign_id == c.id, MessageDeliveryEvent.event_type == "unsubscribed")
            .count()
        )
        accepted = sum(1 for r in recs if r.delivery_status in ("accepted_by_provider", "accepted_by_gmail", "accepted_by_smtp", "sent", "delivered"))
        delivered = sum(1 for r in recs if r.delivery_status == "delivered")
        bounced = sum(1 for r in recs if r.delivery_status == "bounced")
        failed = sum(1 for r in recs if r.delivery_status == "failed")
        simulated = sum(1 for r in recs if r.delivery_status == "simulated")
        attempted = accepted + bounced + failed
        opens = sum(1 for r in recs if r.opens_count > 0)
        clicks = sum(1 for r in recs if r.clicks_count > 0)
        replies = sum(1 for r in recs if r.replied)
        conversions = sum(1 for r in recs if r.converted)

        for k, v in (
            ("attempted", attempted),
            ("accepted_by_provider", accepted),
            ("delivered", delivered),
            ("bounced", bounced),
            ("failed", failed),
            ("simulated", simulated),
            ("opens", opens),
            ("clicks", clicks),
            ("unsubscribes", unsub_events),
            ("replies", replies),
            ("conversions", conversions),
        ):
            totals[k] += v

        denom = max(delivered or accepted, 1)
        camp_rows.append(
            {
                "id": c.id,
                "name": c.name,
                "channel": c.channel,
                "status": c.status,
                "provider_used": c.provider_used or "unassigned",
                "attempted": attempted,
                "accepted_by_provider": accepted,
                "delivered": delivered,
                "bounced": bounced,
                "failed": failed,
                "simulated": simulated,
                "opens": opens,
                "clicks": clicks,
                "unsubscribes": unsub_events,
                "delivery_rate_pct": round(delivered / attempted * 100.0, 1) if attempted > 0 else None,
                "bounce_rate_pct": round(bounced / attempted * 100.0, 1) if attempted > 0 else None,
                "open_rate_pct": round(opens / denom * 100.0, 1) if (delivered or accepted) > 0 else None,
                "ctr_pct": round(clicks / denom * 100.0, 1) if (delivered or accepted) > 0 else None,
                "unsubscribe_rate_pct": round(unsub_events / denom * 100.0, 1) if (delivered or accepted) > 0 else None,
            }
        )

    denom_tot = max(totals["delivered"] or totals["accepted_by_provider"], 1)
    rates = {
        "delivery_rate_pct": round(totals["delivered"] / totals["attempted"] * 100.0, 1) if totals["attempted"] > 0 else None,
        "bounce_rate_pct": round(totals["bounced"] / totals["attempted"] * 100.0, 1) if totals["attempted"] > 0 else None,
        "open_rate_pct": round(totals["opens"] / denom_tot * 100.0, 1) if (totals["delivered"] or totals["accepted_by_provider"]) > 0 else None,
        "ctr_pct": round(totals["clicks"] / denom_tot * 100.0, 1) if (totals["delivered"] or totals["accepted_by_provider"]) > 0 else None,
        "unsubscribe_rate_pct": round(totals["unsubscribes"] / denom_tot * 100.0, 1) if (totals["delivered"] or totals["accepted_by_provider"]) > 0 else None,
        "conversion_rate_pct": round(totals["conversions"] / denom_tot * 100.0, 1) if (totals["delivered"] or totals["accepted_by_provider"]) > 0 else None,
    }

    return {
        "totals": totals,
        "rates": rates,
        "campaigns": camp_rows,
        "metric_definitions": [
            "Accepted by Provider: Message accepted by SMTP/API gateway; not guaranteed delivered to inbox until provider delivery webhook arrives.",
            "Delivered / Bounced: Reported from provider webhook delivery & bounce events.",
            "Open Rate: Pixel/webhook open events; note that email privacy protections (e.g. Apple Mail MPP) and image blocking make open counts approximate rather than proof of human reading.",
            "Simulated: Drafts tested in Simulation Mode; excluded from real delivery/bounce metrics.",
        ],
    }


@router.get("/campaigns/{campaign_id}/export")
def export_campaign_csv(campaign_id: int, db: Session = Depends(get_db)) -> StreamingResponse:
    camp = db.query(CommunicationCampaign).filter(CommunicationCampaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    recs = db.query(CampaignRecipient).filter(CampaignRecipient.campaign_id == campaign_id).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "recipient_name",
            "recipient_email",
            "recipient_phone",
            "validation_status",
            "approval_status",
            "delivery_status",
            "provider_message_id",
            "opens_count",
            "clicks_count",
            "error_message",
            "sent_at",
        ]
    )
    for r in recs:
        writer.writerow(
            [
                r.recipient_name,
                r.recipient_email,
                r.recipient_phone,
                r.validation_status,
                r.approval_status,
                r.delivery_status,
                r.provider_message_id,
                r.opens_count,
                r.clicks_count,
                r.error_message,
                r.sent_at.isoformat() if r.sent_at else "",
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="campaign_{campaign_id}_report.csv"'},
    )


# ==============================================================================
# COMMUNICATION JOURNEY WORKFLOWS (AUTOMATION BRIDGE)
# ==============================================================================

@router.post("/journeys/preset", status_code=status.HTTP_201_CREATED)
def create_journey_workflow_from_preset(
    payload: JourneyPresetCreateRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    preset = JOURNEY_PRESETS.get(payload.preset_key)
    if not preset:
        raise HTTPException(status_code=404, detail="Journey preset not found.")
    wf = AutomationWorkflow(
        workspace_id=payload.workspace_id,
        name=preset["name"],
        description=preset["description"],
        trigger_type=preset["trigger_type"],
        trigger_config_json=json.dumps({"preset_key": payload.preset_key}),
        conditions_json=json.dumps([{"field": "email_consent", "operator": "eq", "value": "opted_in"}]),
        actions_json=json.dumps([{"type": "generate_email_draft", "config": {"campaign_type": preset["campaign_type"]}}]),
        require_approval=payload.require_approval,
        is_enabled=True,
    )
    db.add(wf)
    db.commit()
    db.refresh(wf)
    return {"id": wf.id, "name": wf.name, "trigger_type": wf.trigger_type}


@router.post("/journeys/{workflow_id}/run")
def run_journey_endpoint(
    workflow_id: int,
    dry_run: bool = False,
    inactive_days: int = 30,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == workflow_id).first()
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    return run_communication_journey_workflow(db, wf, inactive_days=inactive_days, dry_run=dry_run)


# ==============================================================================
# GMAIL OAUTH 2.0 SENDER ACCOUNTS (DUAL ACCOUNTS)
# ==============================================================================


def _require_approved_gmail(account_email: str) -> str:
    clean = account_email.strip().lower()
    if clean not in APPROVED_GMAIL_ACCOUNTS:
        raise HTTPException(
            status_code=400,
            detail=f"'{account_email}' is not an approved Gmail sender account. Allowed: {', '.join(APPROVED_GMAIL_ACCOUNTS)}.",
        )
    return clean


@router.get("/gmail/accounts")
def list_gmail_sender_accounts(db: Session = Depends(get_db)) -> dict[str, Any]:
    return serialize_gmail_accounts(db)


@router.put("/gmail/accounts/{account_email}/smtp")
def configure_gmail_smtp_account(
    account_email: str,
    payload: GmailSmtpConfigRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    clean = _require_approved_gmail(account_email)
    try:
        res = save_gmail_smtp_credentials(
            db=db,
            account_email=clean,
            smtp_username=payload.smtp_username or clean,
            app_password=payload.app_password,
            display_name=payload.display_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _maybe_audit_log(
        db,
        None,
        "gmail_smtp_configured",
        clean,
        {"account_email": clean, "smtp_host": res["smtp_host"], "smtp_port": res["smtp_port"]},
    )
    db.commit()
    return res


@router.post("/gmail/accounts/{account_email}/smtp/test")
def test_gmail_smtp_account(account_email: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    clean = _require_approved_gmail(account_email)
    try:
        res = test_gmail_smtp_connection(db, clean)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _maybe_audit_log(
        db,
        None,
        "gmail_smtp_tested",
        clean,
        {"account_email": clean, "connected": res["connected"], "status": res["status"]},
    )
    db.commit()
    return res


@router.delete("/gmail/accounts/{account_email}/smtp")
def delete_gmail_smtp_account(account_email: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    clean = _require_approved_gmail(account_email)
    try:
        res = remove_gmail_smtp_credentials(db, clean)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _maybe_audit_log(db, None, "gmail_smtp_removed", "user", {"account_email": clean})
    db.commit()
    return res


@router.post("/gmail/accounts/{account_email}/connect")
def connect_gmail_sender_account(
    account_email: str,
    workspace_id: int | None = None,
) -> dict[str, Any]:
    clean = _require_approved_gmail(account_email)
    try:
        auth_url = build_gmail_auth_url(clean, workspace_id=workspace_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "account_email": clean,
        "auth_url": auth_url,
    }


def _maybe_audit_log(
    db: Session,
    workspace_id: int | None,
    action: str,
    actor: str,
    details: dict[str, Any],
) -> None:
    ws_id = workspace_id
    if ws_id is None:
        first_ws = db.query(Workspace.id).first()
        ws_id = first_ws[0] if first_ws else None
    if ws_id is not None:
        db.add(
            CommunicationAuditLog(
                workspace_id=ws_id,
                action=action,
                actor=actor,
                details_json=json.dumps(details),
            )
        )


@router.get("/gmail/callback")
def gmail_oauth_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    format: str = "html",
    db: Session = Depends(get_db),
) -> Any:
    settings = get_settings()
    if error:
        if format == "json":
            raise HTTPException(status_code=400, detail=f"Google OAuth returned error: {error}")
        return HTMLResponse(
            status_code=400,
            content=(
                "<html><body style='font-family:Inter,Arial,sans-serif;padding:32px;background:#0f172a;color:#f8fafc;'>"
                "<h2>Gmail Connection Cancelled or Denied</h2>"
                f"<p>Google returned: <code>{error}</code></p>"
                f"<p><a href='{settings.frontend_base_url}/settings' style='color:#818cf8;'>Return to MarketingFlow AI Settings</a></p>"
                "</body></html>"
            ),
        )
    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing OAuth 'code' or 'state' parameter.")

    try:
        result = complete_gmail_oauth_callback(db, code=code, state=state)
    except ValueError as exc:
        if format == "json":
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return HTMLResponse(
            status_code=400,
            content=(
                "<html><body style='font-family:Inter,Arial,sans-serif;padding:32px;background:#0f172a;color:#f8fafc;'>"
                "<h2>Gmail Verification Failed</h2>"
                f"<p>{str(exc)}</p>"
                f"<p><a href='{settings.frontend_base_url}/settings' style='color:#818cf8;'>Return to MarketingFlow AI Settings</a></p>"
                "</body></html>"
            ),
        )

    _maybe_audit_log(
        db,
        result.get("workspace_id"),
        "gmail_account_connected",
        "user_oauth",
        {
            "account_email": result["account_email"],
            "verified_email": result["verified_email"],
        },
    )
    db.commit()

    if format == "json":
        return result

    return HTMLResponse(
        content=(
            "<html><body style='font-family:Inter,Arial,sans-serif;padding:32px;background:#0f172a;color:#f8fafc;'>"
            "<div style='max-width:520px;margin:40px auto;background:#1e293b;padding:28px;border-radius:12px;border:1px solid #334155;'>"
            "<h2 style='color:#34d399;margin-top:0;'>Gmail Sender Connected</h2>"
            f"<p>Verified and connected sender account: <strong>{result['verified_email']}</strong></p>"
            "<p style='color:#94a3b8;font-size:14px;'>OAuth tokens are encrypted locally on the server. You can close this tab and return to MarketingFlow AI.</p>"
            f"<p><a href='{settings.frontend_base_url}/settings' style='display:inline-block;padding:10px 16px;background:#4f46e5;color:#fff;text-decoration:none;border-radius:8px;'>Back to Settings</a></p>"
            "</div></body></html>"
        )
    )


@router.post("/gmail/accounts/{account_email}/verify")
def verify_gmail_sender_account(account_email: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    clean = _require_approved_gmail(account_email)
    try:
        res = verify_gmail_account(db, clean)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return res


@router.post("/gmail/accounts/{account_email}/disconnect")
def disconnect_gmail_sender_account(account_email: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    clean = _require_approved_gmail(account_email)
    try:
        res = disconnect_gmail_account(db, clean)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _maybe_audit_log(db, None, "gmail_account_disconnected", "user", {"account_email": clean})
    db.commit()
    return res


@router.post("/gmail/accounts/{account_email}/test-send")
def send_gmail_test_email(
    account_email: str,
    payload: GmailTestSendRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    clean = _require_approved_gmail(account_email)
    to_norm, to_valid = normalize_email(payload.to_email)
    if not to_valid or not to_norm:
        raise HTTPException(status_code=400, detail="Valid recipient email address is required.")

    # Enforce suppression list even on test emails
    if payload.workspace_id:
        sup = (
            db.query(SuppressionEntry)
            .filter(
                SuppressionEntry.workspace_id == payload.workspace_id,
                SuppressionEntry.channel == "email",
                SuppressionEntry.normalized_value == to_norm,
            )
            .first()
        )
        if sup:
            raise HTTPException(status_code=400, detail=f"Cannot send to '{to_norm}': on suppression/DNC list ({sup.reason}).")

    body_html = _text_to_clean_html(payload.body_text)
    res = send_email_via_approved_gmail(
        db=db,
        sender_email=clean,
        sender_name="MarketingFlow AI",
        to_email=to_norm,
        subject=payload.subject,
        body_text=payload.body_text,
        body_html=body_html,
    )
    _maybe_audit_log(
        db,
        payload.workspace_id,
        "gmail_test_email_sent" if res.success else "gmail_test_email_failed",
        clean,
        {
            "sender_email": clean,
            "to_email": to_norm,
            "delivery_status": res.delivery_status,
            "message_id": res.provider_message_id,
            "error": res.error_message,
        },
    )
    db.commit()
    if not res.success:
        raise HTTPException(status_code=400, detail=res.error_message or "Gmail test email failed.")
    return {
        "success": True,
        "sender_email": clean,
        "to_email": to_norm,
        "delivery_status": res.delivery_status,
        "provider_message_id": res.provider_message_id,
    }


# ==============================================================================
# MANUAL RECIPIENTS, AI REWRITE, DIRECT EMAIL COMPOSER & EMAIL ACTIVITY
# ==============================================================================


@router.post("/contacts/manual-entry")
def manual_recipient_entry(payload: ManualRecipientEntryRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    ws = db.query(Workspace).filter(Workspace.id == payload.workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")
    return preview_and_upsert_manual_recipients(
        db=db,
        workspace_id=payload.workspace_id,
        raw_emails=payload.raw_emails,
        full_name=payload.full_name,
        company_name=payload.company_name,
        product_interest=payload.product_interest,
        email_consent=payload.email_consent,
        save_contacts=payload.save_contacts,
    )


@router.post("/ai/rewrite-email")
def ai_rewrite_email(payload: RewriteEmailRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    ai_cfg = get_effective_ai_config(db)
    return rewrite_email_draft(
        subject=payload.subject,
        body_text=payload.body_text,
        tone=payload.tone,
        instruction=payload.instruction,
        ai_config=ai_cfg,
    )


def _split_email_header_list(raw: str) -> str:
    if not raw.strip():
        return ""
    parsed = parse_manual_email_input(raw)
    invalid = [p["email"] for p in parsed if not p["is_valid"]]
    if invalid:
        raise HTTPException(status_code=400, detail=f"Invalid CC/BCC email address(es): {', '.join(invalid)}")
    return ", ".join(p["email"] for p in parsed if p["is_valid"])


@router.post("/composer/send-direct")
def composer_send_direct(payload: DirectComposerRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    ws = db.query(Workspace).filter(Workspace.id == payload.workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found.")

    sender = _require_approved_gmail(payload.sender_email)
    clean_cc = _split_email_header_list(payload.cc_emails)
    clean_bcc = _split_email_header_list(payload.bcc_emails)

    if not payload.subject.strip():
        raise HTTPException(status_code=400, detail="Email subject cannot be empty.")
    if not payload.body_text.strip() and not payload.body_html.strip():
        raise HTTPException(status_code=400, detail="Email body cannot be empty.")

    # Resolve target contacts (preserving order and deduping by normalized_email)
    contacts_by_email: dict[str, CustomerContact] = {}
    excluded_list: list[dict[str, str]] = []

    if payload.recipient_contact_ids:
        contacts = (
            db.query(CustomerContact)
            .filter(
                CustomerContact.workspace_id == payload.workspace_id,
                CustomerContact.id.in_(payload.recipient_contact_ids),
            )
            .all()
        )
        for c in contacts:
            em = c.normalized_email or normalize_email(c.email)[0]
            if em and em not in contacts_by_email:
                contacts_by_email[em] = c

    if payload.to_emails:
        manual_res = preview_and_upsert_manual_recipients(
            db=db,
            workspace_id=payload.workspace_id,
            raw_emails="\n".join(payload.to_emails),
            email_consent=payload.manual_email_consent,
            save_contacts=True,
        )
        for inv in manual_res["invalid"]:
            excluded_list.append({"email": inv, "reason": "invalid_email", "contact_id": None})
        for r_item in manual_res["recipients"]:
            if not r_item["is_valid"] or r_item["is_duplicate"]:
                continue
            if r_item["contact_id"]:
                c_obj = db.query(CustomerContact).filter(CustomerContact.id == r_item["contact_id"]).first()
                if c_obj and r_item["email"] not in contacts_by_email:
                    contacts_by_email[r_item["email"]] = c_obj
            elif not r_item["eligible"]:
                excluded_list.append({"email": r_item["email"], "reason": r_item["eligibility_status"], "contact_id": None})

    if not contacts_by_email and not excluded_list:
        raise HTTPException(status_code=400, detail="Select or enter at least one valid recipient.")

    eligible_contacts: list[CustomerContact] = []
    consent_warnings: list[str] = []
    for em, c in contacts_by_email.items():
        elig_ok, elig_reason = evaluate_contact_eligibility(
            db,
            payload.workspace_id,
            c,
            channel="email",
            message_category=payload.message_category,
        )
        if elig_ok:
            eligible_contacts.append(c)
        else:
            excluded_list.append({"email": em, "reason": elig_reason, "contact_id": c.id})

    body_text = payload.body_text.strip()
    raw_html = payload.body_html.strip() or _text_to_clean_html(body_text)
    safe_html = sanitize_email_html(raw_html)
    if payload.message_category == "promotional" and "unsubscribe" not in body_text.lower():
        consent_warnings.append("Promotional email draft does not mention an unsubscribe option.")

    # Pre-send confirmation preview without saving or sending
    if not payload.save_draft_only and not payload.confirm_send:
        return {
            "requires_confirmation": True,
            "sender_email": sender,
            "cc_emails": clean_cc,
            "bcc_emails": clean_bcc,
            "subject": payload.subject.strip(),
            "body_text": body_text,
            "body_html": safe_html,
            "eligible_count": len(eligible_contacts),
            "excluded_count": len(excluded_list),
            "eligible_recipients": [
                {
                    "contact_id": c.id,
                    "email": c.normalized_email or c.email,
                    "full_name": c.full_name,
                    "company_name": c.company_name,
                }
                for c in eligible_contacts
            ],
            "excluded_recipients": excluded_list,
            "consent_warnings": consent_warnings,
        }

    # Verify Gmail sender account (SMTP primary or OAuth alternative) before attempting an actual send
    if not payload.save_draft_only:
        if not eligible_contacts:
            raise HTTPException(
                status_code=400,
                detail=f"No eligible recipients remain after consent/DNC filtering ({len(excluded_list)} excluded).",
            )
        try:
            validate_approved_gmail_sender_ready(db, sender)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    camp = CommunicationCampaign(
        workspace_id=payload.workspace_id,
        channel="email",
        name=payload.campaign_name.strip() or "Direct Personalized Email",
        campaign_type=payload.campaign_type,
        message_category=payload.message_category,
        tone=payload.tone,
        sender_email=sender,
        cc_emails=clean_cc,
        bcc_emails=clean_bcc,
        recipient_source_mode="manual" if payload.to_emails and not payload.recipient_contact_ids else "mixed",
        status="draft" if payload.save_draft_only else "approved",
        approved_by="" if payload.save_draft_only else f"composer:{sender}",
        approved_at=None if payload.save_draft_only else datetime.now(timezone.utc),
    )
    db.add(camp)
    db.commit()
    db.refresh(camp)

    for c in eligible_contacts:
        first_name = c.first_name or (c.full_name.split()[0] if c.full_name else "there")
        personal_subj = payload.subject.replace("{{name}}", first_name).replace("{{company}}", c.company_name or "")
        personal_text = body_text.replace("{{name}}", first_name).replace("{{company}}", c.company_name or "")
        personal_html = sanitize_email_html(
            (payload.body_html.strip() or _text_to_clean_html(personal_text))
            .replace("{{name}}", first_name)
            .replace("{{company}}", c.company_name or "")
        )
        qc = run_content_quality_check(
            recipient_name=c.full_name or first_name,
            recipient_email=c.normalized_email or c.email,
            subject=personal_subj,
            body_text=personal_text,
            message_category=payload.message_category,
        )
        db.add(
            CampaignRecipient(
                campaign_id=camp.id,
                workspace_id=payload.workspace_id,
                contact_id=c.id,
                idempotency_key=f"camp_{camp.id}_contact_{c.id}_{c.normalized_email or c.email}",
                unsubscribe_token=uuid.uuid4().hex,
                recipient_name=c.full_name,
                recipient_email=c.normalized_email or c.email,
                subject=personal_subj,
                body_text=personal_text,
                body_html=personal_html,
                quality_score=qc["quality_score"],
                quality_warnings_json=json.dumps(qc["warnings"]),
                validation_status="valid",
                approval_status="approved" if not payload.save_draft_only else "pending",
                delivery_status="draft",
            )
        )

    for idx, ex in enumerate(excluded_list):
        if ex.get("contact_id") is not None:
            db.add(
                CampaignRecipient(
                    campaign_id=camp.id,
                    workspace_id=payload.workspace_id,
                    contact_id=ex["contact_id"],
                    idempotency_key=f"camp_{camp.id}_excluded_{idx}_{ex['email']}",
                    unsubscribe_token=uuid.uuid4().hex,
                    recipient_name="",
                    recipient_email=ex["email"],
                    subject=payload.subject.strip(),
                    body_text=body_text,
                    body_html=safe_html,
                    validation_status=ex["reason"][:100],
                    approval_status="excluded",
                    delivery_status="excluded",
                    error_message=ex["reason"],
                )
            )
    if excluded_list:
        _maybe_audit_log(
            db,
            payload.workspace_id,
            "composer_excluded_recipients",
            sender,
            {"campaign_id": camp.id, "excluded": excluded_list},
        )

    db.commit()

    if payload.save_draft_only:
        return {
            "campaign_id": camp.id,
            "status": "draft",
            "sender_email": sender,
            "eligible_count": len(eligible_contacts),
            "excluded_count": len(excluded_list),
        }

    dispatch_res = dispatch_approved_campaign(db, camp)
    return {
        "campaign_id": camp.id,
        "sender_email": sender,
        "eligible_count": len(eligible_contacts),
        "excluded_count": len(excluded_list),
        **dispatch_res,
    }


@router.post("/campaigns/{campaign_id}/cancel")
def cancel_campaign_dispatch(campaign_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    camp = db.query(CommunicationCampaign).filter(CommunicationCampaign.id == campaign_id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    pending = (
        db.query(CampaignRecipient)
        .filter(
            CampaignRecipient.campaign_id == campaign_id,
            CampaignRecipient.delivery_status.in_(["draft", "queued", "sending"]),
        )
        .all()
    )
    for r in pending:
        r.delivery_status = "cancelled"
        r.approval_status = "excluded"
    camp.status = "cancelled"
    db.commit()
    return {"campaign_id": camp.id, "status": camp.status, "cancelled_recipients": len(pending)}


_DISPLAY_STATUS_LABELS = {
    "draft": "Draft",
    "queued": "Queued",
    "sending": "Sending",
    "accepted_by_smtp": "Accepted by SMTP",
    "accepted_by_gmail": "Accepted by Gmail",
    "sent": "Sent",
    "delivered": "Delivered",
    "failed": "Failed",
    "excluded": "Excluded",
    "cancelled": "Cancelled",
}


@router.get("/activity")
def list_email_activity(
    workspace_id: int | None = None,
    sender_email: str = "",
    campaign_id: int | None = None,
    status_filter: str = Query(default="", alias="status"),
    recipient: str = "",
    date_from: str = "",
    date_to: str = "",
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    q = db.query(CampaignRecipient, CommunicationCampaign).join(
        CommunicationCampaign, CampaignRecipient.campaign_id == CommunicationCampaign.id
    )
    if workspace_id is not None:
        q = q.filter(CommunicationCampaign.workspace_id == workspace_id)
    if sender_email.strip():
        q = q.filter(CommunicationCampaign.sender_email == sender_email.strip().lower())
    if campaign_id is not None:
        q = q.filter(CampaignRecipient.campaign_id == campaign_id)
    if status_filter.strip():
        st = status_filter.strip().lower()
        q = q.filter(CampaignRecipient.delivery_status == st)
    if recipient.strip():
        pattern = f"%{recipient.strip().lower()}%"
        q = q.filter(CampaignRecipient.recipient_email.ilike(pattern))

    rows = q.order_by(CampaignRecipient.id.desc()).limit(limit * 2).all()

    items: list[dict[str, Any]] = []
    status_counts: dict[str, int] = {}

    for r, camp in rows:
        ts_dt = r.sent_at or camp.created_at
        ts_iso = ts_dt.isoformat() if ts_dt else ""
        date_only = ts_iso[:10] if ts_iso else ""
        if date_from and date_only and date_only < date_from[:10]:
            continue
        if date_to and date_only and date_only > date_to[:10]:
            continue

        status_counts[r.delivery_status] = status_counts.get(r.delivery_status, 0) + 1
        items.append(
            {
                "id": r.id,
                "campaign_id": camp.id,
                "campaign_name": camp.name,
                "sender_email": camp.sender_email,
                "recipient_email": r.recipient_email,
                "recipient_name": r.recipient_name,
                "customer_id": r.contact_id,
                "subject": r.subject,
                "timestamp": ts_iso,
                "gmail_message_id": r.provider_message_id,
                "status": r.delivery_status,
                "status_label": _DISPLAY_STATUS_LABELS.get(r.delivery_status, r.delivery_status.title()),
                "error_message": r.error_message,
                "retry_count": r.retry_count,
                "cc_emails": camp.cc_emails,
                "bcc_emails": camp.bcc_emails,
                "recipient_source_mode": camp.recipient_source_mode,
            }
        )
        if len(items) >= limit:
            break

    return {
        "total": len(items),
        "status_counts": status_counts,
        "items": items,
    }
