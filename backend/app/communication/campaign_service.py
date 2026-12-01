from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from typing import Any
import uuid
from sqlalchemy.orm import Session

from app.api.settings import get_effective_ai_config
from app.communication.ai_personalizer import (
    generate_personalized_email,
    generate_personalized_sms,
    render_whatsapp_template_message,
)
from app.communication.gmail_sender import send_email_via_approved_gmail, validate_approved_gmail_sender_ready
from app.communication.providers import (
    get_email_provider,
    respect_rate_limit,
    send_sms_via_provider,
    send_whatsapp_template_via_cloud_api,
)
from app.core.config import get_settings
from app.models.models import (
    CampaignRecipient,
    CommunicationAuditLog,
    CommunicationCampaign,
    CommunicationProviderConfig,
    ConsentRecord,
    CustomerContact,
    MessageDeliveryEvent,
    SuppressionEntry,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_workspace_provider_config(db: Session, workspace_id: int, channel: str) -> CommunicationProviderConfig | None:
    return (
        db.query(CommunicationProviderConfig)
        .filter(
            CommunicationProviderConfig.workspace_id == workspace_id,
            CommunicationProviderConfig.channel == channel,
        )
        .first()
    )


def evaluate_contact_eligibility(
    db: Session,
    workspace_id: int,
    contact: CustomerContact,
    channel: str,
    message_category: str = "promotional",
    frequency_cap_days: int = 7,
    frequency_cap_max: int = 3,
) -> tuple[bool, str]:
    """Verify valid address/phone, suppression list, explicit consent, and frequency caps."""
    if channel == "email":
        if not contact.is_valid_email or not contact.normalized_email:
            return False, "invalid"
        target_val = contact.normalized_email
    else:
        if not contact.is_valid_phone or not contact.normalized_phone:
            return False, "invalid"
        target_val = contact.normalized_phone

    # Suppression check (channel-specific or 'all')
    sup = (
        db.query(SuppressionEntry)
        .filter(
            SuppressionEntry.workspace_id == workspace_id,
            SuppressionEntry.normalized_value == target_val,
            SuppressionEntry.channel.in_([channel, "all"]),
        )
        .first()
    )
    if sup:
        return False, "suppressed"

    # Consent check (for promotional messages, explicit 'opted_in' is mandatory; never inferred!)
    consent = (
        db.query(ConsentRecord)
        .filter(
            ConsentRecord.workspace_id == workspace_id,
            ConsentRecord.contact_id == contact.id,
            ConsentRecord.channel == channel,
        )
        .first()
    )
    consent_status = consent.status if consent else "unknown"
    if consent_status == "opted_out":
        return False, "suppressed"
    if message_category == "promotional" and consent_status != "opted_in":
        return False, "no_consent"

    # Frequency cap check for promotional campaigns
    if message_category == "promotional" and frequency_cap_days > 0 and frequency_cap_max > 0:
        cutoff = utcnow() - timedelta(days=frequency_cap_days)
        recent_sends = (
            db.query(CampaignRecipient)
            .filter(
                CampaignRecipient.workspace_id == workspace_id,
                CampaignRecipient.contact_id == contact.id,
                CampaignRecipient.delivery_status.in_(["sent", "accepted_by_provider", "accepted_by_gmail", "accepted_by_smtp", "delivered", "simulated"]),
                CampaignRecipient.sent_at >= cutoff,
            )
            .count()
        )
        if recent_sends >= frequency_cap_max:
            return False, "frequency_capped"

    return True, "valid"


def filter_contacts_by_targeting(
    db: Session,
    workspace_id: int,
    targeting: dict[str, Any],
) -> list[CustomerContact]:
    query = db.query(CustomerContact).filter(CustomerContact.workspace_id == workspace_id)

    if targeting.get("source_dataset_id"):
        query = query.filter(CustomerContact.source_dataset_id == int(targeting["source_dataset_id"]))
    if targeting.get("location"):
        query = query.filter(CustomerContact.location.ilike(f"%{targeting['location'].strip()}%"))
    if targeting.get("lead_status"):
        query = query.filter(CustomerContact.lead_status.ilike(f"%{targeting['lead_status'].strip()}%"))
    if targeting.get("customer_category"):
        query = query.filter(CustomerContact.customer_category.ilike(f"%{targeting['customer_category'].strip()}%"))
    if targeting.get("product_interest"):
        query = query.filter(CustomerContact.product_interest.ilike(f"%{targeting['product_interest'].strip()}%"))
    if targeting.get("min_lead_score") is not None and targeting.get("min_lead_score") != "":
        query = query.filter(CustomerContact.lead_score >= float(targeting["min_lead_score"]))
    if targeting.get("has_previous_interaction"):
        query = query.filter(CustomerContact.previous_interactions != "")
    if targeting.get("not_converted_only"):
        query = query.filter(~CustomerContact.lead_status.ilike("%converted%"), ~CustomerContact.lead_status.ilike("%won%"))
    if targeting.get("last_purchase_before"):
        query = query.filter(
            CustomerContact.last_purchase_date.isnot(None),
            CustomerContact.last_purchase_date <= str(targeting["last_purchase_before"]),
        )

    return query.order_by(CustomerContact.id.asc()).all()


def generate_campaign_drafts(
    db: Session,
    campaign: CommunicationCampaign,
    contact_ids: list[int] | None = None,
    use_ai_llm: bool = False,
) -> dict[str, Any]:
    targeting = json.loads(campaign.target_segment_json or "{}")
    if contact_ids:
        contacts = (
            db.query(CustomerContact)
            .filter(CustomerContact.workspace_id == campaign.workspace_id, CustomerContact.id.in_(contact_ids))
            .all()
        )
    else:
        contacts = filter_contacts_by_targeting(db, campaign.workspace_id, targeting)

    prov_cfg = get_workspace_provider_config(db, campaign.workspace_id, campaign.channel)
    settings = get_settings()
    freq_days = prov_cfg.frequency_cap_days if prov_cfg else settings.comm_frequency_cap_days
    freq_max = prov_cfg.frequency_cap_max if prov_cfg else settings.comm_frequency_cap_max

    ai_cfg = get_effective_ai_config(db)
    campaign_cfg = {
        "campaign_type": campaign.campaign_type,
        "message_category": campaign.message_category,
        "objective": campaign.objective,
        "product_info": campaign.product_info,
        "main_offer": campaign.main_offer,
        "cta": campaign.cta,
        "brand_name": campaign.brand_name or (prov_cfg.sender_name if prov_cfg else "Marketing Team"),
        "tone": campaign.tone,
        "important_details": campaign.important_details,
        "dlt_template_id": campaign.dlt_template_id,
        "whatsapp_template_name": campaign.whatsapp_template_name,
        "use_ai_llm": use_ai_llm,
    }

    # Clear existing un-sent drafts on regeneration
    db.query(CampaignRecipient).filter(
        CampaignRecipient.campaign_id == campaign.id,
        CampaignRecipient.delivery_status.in_(["draft", "pending_approval"]),
    ).delete(synchronize_session=False)
    db.flush()

    existing_keys = {
        r.idempotency_key
        for r in db.query(CampaignRecipient).filter(CampaignRecipient.campaign_id == campaign.id).all()
    }

    seen_targets: set[str] = set()
    created_count = 0
    eligible_count = 0
    ineligible_count = 0
    body_hashes: dict[str, int] = {}
    new_recipients: list[CampaignRecipient] = []

    for contact in contacts:
        target_key = contact.normalized_email if campaign.channel == "email" else contact.normalized_phone
        is_dup = bool(target_key and target_key in seen_targets)
        if target_key:
            seen_targets.add(target_key)

        if is_dup:
            val_ok, val_status = False, "duplicate"
        else:
            val_ok, val_status = evaluate_contact_eligibility(
                db=db,
                workspace_id=campaign.workspace_id,
                contact=contact,
                channel=campaign.channel,
                message_category=campaign.message_category,
                frequency_cap_days=freq_days,
                frequency_cap_max=freq_max,
            )

        idem_key = f"camp_{campaign.id}_contact_{contact.id}_{target_key or 'none'}"
        if idem_key in existing_keys:
            continue

        unsub_token = uuid.uuid4().hex
        unsub_url = f"{settings.public_base_url}/api/communication/unsubscribe/{unsub_token}"

        cust_dict = {
            "first_name": contact.first_name,
            "full_name": contact.full_name,
            "company_name": contact.company_name,
            "location": contact.location,
            "product_interest": contact.product_interest,
            "previous_interactions": contact.previous_interactions,
            "lead_status": contact.lead_status,
            "purchase_history": contact.purchase_history,
            "last_purchase_date": contact.last_purchase_date,
            "email": contact.normalized_email or contact.email,
        }

        if campaign.channel == "email":
            gen = generate_personalized_email(cust_dict, campaign_cfg, ai_cfg, unsubscribe_url=unsub_url)
            subj = gen["subject"]
            subj_vars = gen["subject_variants"]
            body_txt = gen["body_text"]
            body_html = gen["body_html"]
            q_score = gen["quality_score"]
            q_warn = gen["quality_warnings"]
        elif campaign.channel == "sms":
            gen_sms = generate_personalized_sms(cust_dict, campaign_cfg)
            subj = ""
            subj_vars = []
            body_txt = gen_sms["body_text"]
            body_html = ""
            q_score = 100.0 if not gen_sms["warnings"] else 80.0
            q_warn = gen_sms["warnings"]
        else:
            gen_wa = render_whatsapp_template_message(cust_dict, campaign_cfg)
            subj = gen_wa["template_name"]
            subj_vars = gen_wa["variables"]
            body_txt = gen_wa["body_text"]
            body_html = ""
            q_score = 100.0
            q_warn = []

        if not val_ok:
            q_warn = [f"Validation blocked: {val_status}"] + q_warn

        body_hashes[body_txt] = body_hashes.get(body_txt, 0) + 1

        rec = CampaignRecipient(
            campaign_id=campaign.id,
            contact_id=contact.id,
            workspace_id=campaign.workspace_id,
            idempotency_key=idem_key,
            unsubscribe_token=unsub_token,
            recipient_name=contact.full_name or contact.first_name or "Unnamed Contact",
            recipient_email=contact.normalized_email or contact.email,
            recipient_phone=contact.normalized_phone or contact.phone,
            subject=subj,
            subject_variants_json=json.dumps(subj_vars),
            body_text=body_txt,
            body_html=body_html,
            quality_score=q_score,
            quality_warnings_json=json.dumps(q_warn),
            validation_status=val_status,
            approval_status="pending" if val_ok else "excluded",
            delivery_status="draft",
        )
        db.add(rec)
        new_recipients.append(rec)
        created_count += 1
        if val_ok:
            eligible_count += 1
        else:
            ineligible_count += 1

    # Flag duplicate content across multiple valid recipients
    if len(new_recipients) > 1:
        for rec in new_recipients:
            if rec.validation_status == "valid" and body_hashes.get(rec.body_text, 0) > 1:
                warns = json.loads(rec.quality_warnings_json or "[]")
                warns.append("Duplicate message content matches another recipient (consider adding personalization columns).")
                rec.quality_warnings_json = json.dumps(warns)

    campaign.status = "pending_approval" if eligible_count > 0 else "draft"
    db.commit()

    return {
        "campaign_id": campaign.id,
        "generated_count": created_count,
        "eligible_count": eligible_count,
        "ineligible_count": ineligible_count,
    }


def dispatch_approved_campaign(
    db: Session,
    campaign: CommunicationCampaign,
    only_failed_retry: bool = False,
) -> dict[str, Any]:
    """Execute sending for approved, valid recipients with idempotency, rate limits, and real logs."""
    if campaign.status == "cancelled":
        raise ValueError("Cannot send a cancelled campaign.")
    if not campaign.approved_at:
        raise ValueError("Campaign must be explicitly approved before sending.")

    if campaign.channel == "email" and campaign.sender_email:
        # Validate sender Gmail account is connected & verified (SMTP primary or OAuth alternative)
        validate_approved_gmail_sender_ready(db, campaign.sender_email)

    prov_cfg = get_workspace_provider_config(db, campaign.workspace_id, campaign.channel)
    settings = get_settings()
    rate_limit = prov_cfg.rate_limit_per_minute if prov_cfg else 30

    statuses_to_send = ["failed"] if only_failed_retry else ["draft", "pending_approval", "scheduled", "queued"]
    recipients = (
        db.query(CampaignRecipient)
        .filter(
            CampaignRecipient.campaign_id == campaign.id,
            CampaignRecipient.approval_status == "approved",
            CampaignRecipient.validation_status == "valid",
            CampaignRecipient.delivery_status.in_(statuses_to_send),
        )
        .order_by(CampaignRecipient.id.asc())
        .all()
    )

    if not recipients:
        return {"campaign_id": campaign.id, "attempted": 0, "succeeded": 0, "failed": 0, "status": campaign.status}

    campaign.status = "sending"
    db.commit()

    succeeded = 0
    failed = 0
    simulated_count = 0
    used_provider = ""

    for idx, rec in enumerate(recipients):
        # Double-check suppression & idempotency right before send
        contact = db.query(CustomerContact).filter(CustomerContact.id == rec.contact_id).first()
        if not contact:
            rec.delivery_status = "failed"
            rec.error_message = "Contact record missing."
            failed += 1
            continue

        still_ok, reason = evaluate_contact_eligibility(
            db, campaign.workspace_id, contact, campaign.channel, campaign.message_category,
            frequency_cap_days=0, frequency_cap_max=0,
        )
        if not still_ok:
            rec.validation_status = reason
            rec.delivery_status = "cancelled"
            rec.error_message = f"Skipped at send time due to {reason}."
            failed += 1
            continue

        rec.delivery_status = "queued"
        db.flush()

        if campaign.channel == "email":
            unsub_url = f"{settings.public_base_url}/api/communication/unsubscribe/{rec.unsubscribe_token}"
            headers = {"List-Unsubscribe": f"<{unsub_url}>"} if campaign.message_category == "promotional" else None
            sender_name = campaign.brand_name or (prov_cfg.sender_name if prov_cfg and prov_cfg.sender_name else settings.email_sender_name)

            if campaign.sender_email:
                # Real Gmail sending using the selected Gmail account (SMTP primary, OAuth alternative)
                res = send_email_via_approved_gmail(
                    db=db,
                    sender_email=campaign.sender_email,
                    sender_name=sender_name,
                    to_email=rec.recipient_email,
                    subject=rec.subject,
                    body_text=rec.body_text,
                    body_html=rec.body_html,
                    cc_emails=campaign.cc_emails or "",
                    bcc_emails=campaign.bcc_emails or "",
                    headers=headers,
                )
                used_provider = f"{res.provider_name}:{campaign.sender_email}"
            else:
                provider = get_email_provider(prov_cfg.provider_name if prov_cfg else None)
                used_provider = provider.name
                sender_email = (prov_cfg.sender_email if prov_cfg and prov_cfg.sender_email else settings.email_sender_address)
                res = provider.send_email(
                    sender_name=sender_name,
                    sender_email=sender_email,
                    to_email=rec.recipient_email,
                    subject=rec.subject,
                    body_text=rec.body_text,
                    body_html=rec.body_html,
                    headers=headers,
                )
        elif campaign.channel == "sms":
            sms_prov = prov_cfg.provider_name if prov_cfg else settings.sms_provider
            used_provider = sms_prov
            res = send_sms_via_provider(
                provider_name=sms_prov,
                to_phone=rec.recipient_phone,
                body_text=rec.body_text,
                dlt_template_id=campaign.dlt_template_id,
                dlt_entity_id=prov_cfg.dlt_entity_id if prov_cfg else "",
                sender_id=prov_cfg.dlt_header_id if prov_cfg else "",
                message_category=campaign.message_category,
            )
        else:
            used_provider = "whatsapp_cloud"
            res = send_whatsapp_template_via_cloud_api(
                to_phone=rec.recipient_phone,
                template_name=campaign.whatsapp_template_name,
                variables=json.loads(rec.subject_variants_json or "[]"),
                phone_number_id_override=prov_cfg.whatsapp_phone_number_id if prov_cfg else "",
            )

        if res.success:
            rec.delivery_status = res.delivery_status
            rec.provider_message_id = res.provider_message_id
            rec.error_message = ""
            rec.sent_at = utcnow()
            if res.is_simulated:
                simulated_count += 1
            else:
                succeeded += 1
            db.add(
                MessageDeliveryEvent(
                    workspace_id=campaign.workspace_id,
                    campaign_id=campaign.id,
                    recipient_id=rec.id,
                    event_type=res.delivery_status,
                    provider_event_id=res.provider_message_id,
                    details_json=json.dumps({"provider": res.provider_name, "simulated": res.is_simulated}),
                )
            )
        else:
            rec.delivery_status = "failed"
            rec.retry_count += 1
            rec.error_message = res.error_message
            failed += 1
            db.add(
                MessageDeliveryEvent(
                    workspace_id=campaign.workspace_id,
                    campaign_id=campaign.id,
                    recipient_id=rec.id,
                    event_type="failed",
                    details_json=json.dumps({"error": res.error_message, "provider": res.provider_name}),
                )
            )

        respect_rate_limit(idx + 1, rate_limit)

    campaign.provider_used = used_provider
    if failed > 0 and (succeeded + simulated_count) == 0:
        campaign.status = "failed"
    elif failed > 0:
        campaign.status = "partially_failed"
    elif simulated_count > 0:
        campaign.status = "simulated"
    else:
        campaign.status = "completed"

    db.add(
        CommunicationAuditLog(
            workspace_id=campaign.workspace_id,
            action="campaign_dispatched",
            target_type="campaign",
            target_id=str(campaign.id),
            summary=f"Dispatched '{campaign.name}' via {used_provider}: accepted={succeeded}, simulated={simulated_count}, failed={failed}.",
            details_json=json.dumps({"provider": used_provider, "accepted": succeeded, "simulated": simulated_count, "failed": failed}),
        )
    )
    db.commit()

    return {
        "campaign_id": campaign.id,
        "provider_used": used_provider,
        "attempted": len(recipients),
        "accepted_by_provider": succeeded,
        "simulated": simulated_count,
        "failed": failed,
        "status": campaign.status,
    }


def process_due_scheduled_campaigns(db: Session) -> int:
    now = utcnow()
    due = (
        db.query(CommunicationCampaign)
        .filter(
            CommunicationCampaign.status == "scheduled",
            CommunicationCampaign.scheduled_at <= now,
            CommunicationCampaign.approved_at.isnot(None),
        )
        .all()
    )
    count = 0
    for camp in due:
        try:
            dispatch_approved_campaign(db, camp)
            count += 1
        except Exception:
            continue
    return count
