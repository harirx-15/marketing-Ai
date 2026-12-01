from __future__ import annotations

import html
import json
import re
from typing import Any

from app.ai.provider import call_ai_provider


EMAIL_CAMPAIGN_TYPES: dict[str, dict[str, str]] = {
    "welcome": {"label": "Welcome Email", "default_cta": "Explore your getting-started guide"},
    "product_recommendation": {"label": "Product Recommendation", "default_cta": "Review tailored recommendations"},
    "promotional_offer": {"label": "Promotional Offer", "default_cta": "Claim offer details"},
    "new_product_announcement": {"label": "New Product Announcement", "default_cta": "See what is new"},
    "follow_up": {"label": "Sales Enquiry Follow-Up", "default_cta": "Reply to schedule a short discussion"},
    "abandoned_cart": {"label": "Abandoned Cart Reminder", "default_cta": "Return to your saved selection"},
    "re_engagement": {"label": "Customer Re-engagement", "default_cta": "Let us know how we can help"},
    "appointment_reminder": {"label": "Appointment Reminder", "default_cta": "Confirm or reschedule your slot"},
    "feedback_request": {"label": "Customer Feedback Request", "default_cta": "Share your 1-minute feedback"},
    "purchase_confirmation": {"label": "Purchase Confirmation", "default_cta": "View your order summary"},
    "renewal_reminder": {"label": "Renewal Reminder", "default_cta": "Review your renewal options"},
    "lead_nurturing": {"label": "Lead Nurturing", "default_cta": "Book a brief consultation"},
    "thank_you": {"label": "Thank-You Email", "default_cta": "Reach out anytime if we can assist"},
    "customer_support": {"label": "Customer Support Email", "default_cta": "Reply directly if you need further assistance"},
    "custom": {"label": "Custom Marketing Email", "default_cta": "Reply to connect with our team"},
}

TONE_OPENINGS = {
    "professional": "Thank you for connecting with our team.",
    "formal": "I trust this message finds you well.",
    "friendly": "Hope you're having a great week!",
    "sales_focused": "We wanted to share how our team can help accelerate your goals.",
    "professional_b2b": "Thank you for connecting with our team.",
    "promotional": "We wanted to share an update tailored to your interests.",
    "concise": "",
    "follow_up": "I wanted to follow up briefly regarding your recent interest.",
    "custom": "",
}

SPAMMY_PHRASES = ("free!!!", "act now!!!", "100% guaranteed", "urgent!!!", "click here immediately", "limited time only!!!")


def _safe_val(v: Any) -> str:
    if v is None:
        return ""
    s = str(v).strip()
    if s.lower() in {"nan", "none", "null", "undefined", "n/a"}:
        return ""
    return s


def generate_personalized_email(
    customer: dict[str, Any],
    campaign_cfg: dict[str, Any],
    ai_config: dict[str, Any] | None = None,
    unsubscribe_url: str | None = None,
) -> dict[str, Any]:
    """Generate a personalized email using verified customer attributes without fabricating details."""
    first_name = _safe_val(customer.get("first_name"))
    if not first_name:
        full = _safe_val(customer.get("full_name"))
        first_name = full.split()[0] if full else ""
    company = _safe_val(customer.get("company_name"))
    location = _safe_val(customer.get("location"))
    interest = _safe_val(customer.get("product_interest"))
    prev_interaction = _safe_val(customer.get("previous_interactions"))
    lead_status = _safe_val(customer.get("lead_status"))
    purchase_history = _safe_val(customer.get("purchase_history"))
    last_purchase_date = _safe_val(customer.get("last_purchase_date"))

    ctype = campaign_cfg.get("campaign_type", "follow_up")
    tone = campaign_cfg.get("tone", "professional_b2b")
    brand = _safe_val(campaign_cfg.get("brand_name")) or "Marketing Team"
    objective = _safe_val(campaign_cfg.get("objective"))
    product_info = _safe_val(campaign_cfg.get("product_info"))
    main_offer = _safe_val(campaign_cfg.get("main_offer"))
    cta = _safe_val(campaign_cfg.get("cta")) or EMAIL_CAMPAIGN_TYPES.get(ctype, {}).get("default_cta", "Reply to connect")
    important_details = _safe_val(campaign_cfg.get("important_details"))
    msg_category = campaign_cfg.get("message_category", "promotional")

    # Deterministic context-grounded draft (always available offline & as safety fallback)
    draft = _deterministic_email_draft(
        first_name=first_name,
        company=company,
        location=location,
        interest=interest,
        prev_interaction=prev_interaction,
        lead_status=lead_status,
        purchase_history=purchase_history,
        last_purchase_date=last_purchase_date,
        ctype=ctype,
        tone=tone,
        brand=brand,
        objective=objective,
        product_info=product_info,
        main_offer=main_offer,
        cta=cta,
        important_details=important_details,
    )

    # Optional LLM enhancement when configured (strictly excluding internal lead_score & PII like phone/email)
    provider = (ai_config or {}).get("ai_provider", "none")
    api_key = ((ai_config or {}).get("_api_key") or "").strip()
    used_provider = "local_personalization_engine"

    if provider and provider != "none" and (api_key or provider == "ollama") and campaign_cfg.get("use_ai_llm", True):
        safe_customer_ctx = {
            "first_name": first_name,
            "company_name": company,
            "location": location,
            "product_interest": interest,
            "previous_interactions": prev_interaction,
            "lead_status": lead_status,
            "purchase_history": purchase_history,
            "last_purchase_date": last_purchase_date,
        }
        safe_customer_ctx = {k: v for k, v in safe_customer_ctx.items() if v}
        sys_prompt = (
            "You are an expert CRM email copywriter. Write ONE personalized email strictly using ONLY the verified "
            "customer fields and campaign brief provided. Rules:\n"
            "1. Never invent discounts, prices, past purchases, enquiries, or delivery dates.\n"
            "2. Never insert 'null', 'undefined', or empty brackets.\n"
            "3. Never reveal internal lead scores.\n"
            "4. If a field is missing, omit it naturally.\n"
            "Respond ONLY as JSON with keys: subject (string), subject_variants (list of 3 strings), body_text (string)."
        )
        usr_prompt = json.dumps(
            {
                "customer": safe_customer_ctx,
                "campaign_type": ctype,
                "tone": tone,
                "brand_name": brand,
                "objective": objective,
                "product_info": product_info,
                "main_offer": main_offer,
                "cta": cta,
                "important_details": important_details,
            }
        )
        try:
            llm_out = call_ai_provider(
                provider=provider,
                api_key=api_key,
                model=(ai_config or {}).get("ai_model") or "",
                base_url=(ai_config or {}).get("ai_base_url") or "",
                system_prompt=sys_prompt,
                user_prompt=usr_prompt,
                expect_json=True,
            )
            if llm_out and isinstance(llm_out.get("body_text"), str) and isinstance(llm_out.get("subject"), str):
                draft["subject"] = llm_out["subject"].strip()
                draft["subject_variants"] = [str(s).strip() for s in (llm_out.get("subject_variants") or [])[:3]] or draft["subject_variants"]
                draft["body_text"] = llm_out["body_text"].strip()
                used_provider = provider
        except Exception:
            used_provider = "local_personalization_engine"

    # Append compliant unsubscribe mechanism for promotional emails
    body_text = draft["body_text"]
    if msg_category == "promotional" and "unsubscribe" not in body_text.lower():
        unsub_line = (
            f"\n\n---\nTo unsubscribe from future marketing emails, visit: {unsubscribe_url}"
            if unsubscribe_url
            else "\n\n---\nYou can unsubscribe from promotional emails at any time via your preference link."
        )
        body_text = body_text + unsub_line

    body_html = _text_to_clean_html(body_text, unsubscribe_url if msg_category == "promotional" else None)

    qc = run_content_quality_check(
        recipient_name=first_name or _safe_val(customer.get("full_name")),
        recipient_email=_safe_val(customer.get("email")),
        subject=draft["subject"],
        body_text=body_text,
        message_category=msg_category,
        main_offer=main_offer,
    )

    return {
        "subject": draft["subject"],
        "subject_variants": draft["subject_variants"],
        "body_text": body_text,
        "body_html": body_html,
        "quality_score": qc["quality_score"],
        "quality_warnings": qc["warnings"],
        "provider_used": used_provider,
    }


def _deterministic_email_draft(**kw: str) -> dict[str, Any]:
    first = kw["first_name"]
    company = kw["company"]
    location = kw["location"]
    interest = kw["interest"]
    prev = kw["prev_interaction"]
    status = kw["lead_status"]
    purch = kw["purchase_history"]
    last_purch = kw["last_purchase_date"]
    ctype = kw["ctype"]
    tone = kw["tone"]
    brand = kw["brand"]
    objective = kw["objective"]
    product_info = kw["product_info"]
    main_offer = kw["main_offer"]
    cta = kw["cta"]
    important = kw["important_details"]

    greeting = f"Hi {first}," if first else "Hello,"
    subject_topic = interest or product_info or EMAIL_CAMPAIGN_TYPES.get(ctype, {}).get("label", "an update")

    if ctype == "follow_up":
        subject = f"Following up on your {interest} enquiry" if interest else f"Following up from {brand}"
    elif ctype == "welcome":
        subject = f"Welcome{f' {first}' if first else ''} — getting started with {brand}"
    elif ctype == "abandoned_cart":
        subject = f"Your {subject_topic} selection is still saved"
    elif ctype == "re_engagement":
        subject = f"Checking in{f' with {company}' if company else ''} from {brand}"
    elif ctype == "purchase_confirmation":
        subject = f"Thank you for your order{f' — {purch}' if purch else ''}"
    elif ctype == "renewal_reminder":
        subject = f"Upcoming renewal reminder{f' for {company}' if company else ''}"
    elif ctype == "feedback_request":
        subject = f"Quick question about your experience with {brand}"
    elif ctype == "promotional_offer":
        subject = f"{main_offer or f'Update on {subject_topic}'}{f' for {company}' if company else ''}"
    else:
        subject = f"{subject_topic}{f' — {company}' if company else ''}"

    variants = [
        subject,
        f"{first + ', ' if first else ''}{subject_topic} — next steps with {brand}",
        f"{brand}: {cta}",
    ]

    paragraphs: list[str] = [greeting]

    opening = TONE_OPENINGS.get(tone, "")
    if opening and tone != "follow_up":
        paragraphs.append(opening)

    if prev:
        paragraphs.append(
            f"Thank you for your interest{f' in {interest}' if interest else ''}. Following up on your earlier interaction ({prev}), "
            f"we wanted to check how we can best support {company or 'your team'}."
        )
    elif interest:
        paragraphs.append(
            f"Thank you for showing interest in {interest}. "
            + (f"We work with teams{f' in {location}' if location else ''} looking for practical {interest} solutions." if company or location else "")
        )
    elif purch:
        paragraphs.append(
            f"We appreciate your past business with us ({purch}" + (f" on {last_purchase_date}" if last_purchase_date else "") + ")."
        )
    else:
        paragraphs.append(f"We are reaching out from {brand}" + (f" regarding {objective}." if objective else "."))

    if product_info:
        paragraphs.append(product_info)

    if main_offer:
        paragraphs.append(f"Current details: {main_offer}.")

    if status and status.lower() in {"interested", "qualified", "proposal sent", "demo scheduled"} and not prev:
        paragraphs.append(
            f"Since your enquiry is currently in the {status} stage, our team is ready to share tailored next steps"
            + (f" for {company}" if company else "")
            + "."
        )

    if important:
        paragraphs.append(important)

    if tone == "concise":
        paragraphs = [greeting, paragraphs[1] if len(paragraphs) > 1 else "", main_offer or product_info, f"{cta}?"]
        paragraphs = [p for p in paragraphs if p]
    else:
        paragraphs.append(f"{cta} — simply reply to this email and our team will be glad to assist.")

    paragraphs.append(f"Best regards,\n{brand}")

    return {
        "subject": subject[:180],
        "subject_variants": variants,
        "body_text": "\n\n".join(paragraphs),
    }


def _text_to_clean_html(body_text: str, unsubscribe_url: str | None = None) -> str:
    parts = [p.strip() for p in body_text.split("\n\n") if p.strip()]
    html_paras = []
    for p in parts:
        if p.startswith("---"):
            continue
        escaped = html.escape(p).replace("\n", "<br/>")
        html_paras.append(f"<p style='margin:0 0 14px 0;line-height:1.55;color:#1e293b;'>{escaped}</p>")
    footer = ""
    if unsubscribe_url:
        safe_url = html.escape(unsubscribe_url)
        footer = (
            f"<hr style='border:none;border-top:1px solid #e2e8f0;margin:20px 0;'/>"
            f"<p style='font-size:12px;color:#64748b;'>If you no longer wish to receive marketing emails, "
            f"<a href='{safe_url}' style='color:#4f46e5;'>unsubscribe here</a>.</p>"
        )
    return (
        "<div style='font-family:Inter,Arial,sans-serif;max-width:600px;margin:0 auto;padding:20px;font-size:14px;'>"
        + "".join(html_paras)
        + footer
        + "</div>"
    )


def rewrite_email_draft(
    subject: str,
    body_text: str,
    tone: str = "professional",
    instruction: str = "Improve clarity and polish while preserving all verified facts.",
    ai_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Rewrite an existing email draft using configured AI provider with deterministic tone fallback."""
    clean_subject = (subject or "").strip()
    clean_body = (body_text or "").strip()
    if not clean_body:
        return {
            "subject": clean_subject,
            "body_text": "",
            "body_html": "",
            "provider_used": "none",
        }

    provider = (ai_config or {}).get("ai_provider", "none")
    api_key = ((ai_config or {}).get("_api_key") or "").strip()
    used_provider = "local_rewrite_engine"
    new_subject = clean_subject
    new_body = clean_body

    if provider and provider != "none" and (api_key or provider == "ollama"):
        sys_prompt = (
            "You are an expert marketing email editor. Rewrite the user's draft in the requested tone and instruction. "
            "Preserve every fact, company name, date, number, and link accurately without inventing claims or placeholders. "
            "Respond ONLY as JSON with keys: subject (string), body_text (string)."
        )
        usr_prompt = json.dumps(
            {
                "tone": tone,
                "instruction": instruction,
                "subject": clean_subject,
                "body_text": clean_body,
            }
        )
        try:
            llm_out = call_ai_provider(
                provider=provider,
                api_key=api_key,
                model=(ai_config or {}).get("ai_model") or "",
                base_url=(ai_config or {}).get("ai_base_url") or "",
                system_prompt=sys_prompt,
                user_prompt=usr_prompt,
                expect_json=True,
            )
            if llm_out and isinstance(llm_out.get("body_text"), str) and llm_out["body_text"].strip():
                new_body = llm_out["body_text"].strip()
                if isinstance(llm_out.get("subject"), str) and llm_out["subject"].strip():
                    new_subject = llm_out["subject"].strip()
                used_provider = provider
        except Exception:
            used_provider = "local_rewrite_engine"

    if used_provider == "local_rewrite_engine":
        lines = [ln.strip() for ln in clean_body.splitlines()]
        opening = TONE_OPENINGS.get(tone, "")
        non_empty = [ln for ln in lines if ln]
        if tone == "concise" and len(non_empty) > 3:
            new_body = "\n\n".join([non_empty[0], non_empty[1], non_empty[-1]])
        elif opening and opening.lower() not in clean_body.lower():
            if non_empty and non_empty[0].endswith(","):
                new_body = non_empty[0] + "\n\n" + opening + "\n\n" + "\n\n".join(non_empty[1:])
            else:
                new_body = opening + "\n\n" + clean_body
        if tone == "sales_focused" and "next step" not in new_body.lower():
            new_body += "\n\nWould you be open to a quick 15-minute call this week to explore next steps?"
        elif tone == "friendly" and "!" not in (new_subject or ""):
            new_subject = new_subject

    return {
        "subject": new_subject[:180],
        "body_text": new_body,
        "body_html": _text_to_clean_html(new_body),
        "provider_used": used_provider,
    }


def run_content_quality_check(
    recipient_name: str,
    recipient_email: str,
    subject: str,
    body_text: str,
    message_category: str = "promotional",
    main_offer: str = "",
) -> dict[str, Any]:
    warnings: list[str] = []
    score = 100.0

    if not recipient_name:
        warnings.append("Customer name missing; fallback generic greeting used.")
        score -= 5
    if not recipient_email:
        warnings.append("Missing email address.")
        score -= 40
    if not subject.strip():
        warnings.append("Empty email subject.")
        score -= 30
    if not body_text.strip():
        warnings.append("Empty email body.")
        score -= 40

    # Broken template tokens or null placeholders
    if re.search(r"\{\{.*?\}\}|\b(null|undefined|nan)\b", f"{subject} {body_text}", re.IGNORECASE):
        warnings.append("Potential unresolved placeholder or null/undefined token detected.")
        score -= 35

    lower_body = body_text.lower()
    if message_category == "promotional" and "unsubscribe" not in lower_body:
        warnings.append("Missing unsubscribe mechanism for promotional email.")
        score -= 20

    if any(phrase in lower_body for phrase in SPAMMY_PHRASES):
        warnings.append("Excessive promotional / spam-trigger phrasing detected.")
        score -= 15

    # Unsupported claim check: discount % mentioned in body when user provided no main_offer
    if not main_offer and re.search(r"\b\d{1,2}%\s*(off|discount)\b", lower_body):
        warnings.append("Discount percentage appears in body without a configured main offer.")
        score -= 20

    return {
        "quality_score": max(0.0, round(score, 1)),
        "warnings": warnings,
    }


def generate_personalized_sms(customer: dict[str, Any], campaign_cfg: dict[str, Any]) -> dict[str, Any]:
    first_name = _safe_val(customer.get("first_name")) or (_safe_val(customer.get("full_name")).split()[0] if _safe_val(customer.get("full_name")) else "")
    interest = _safe_val(customer.get("product_interest")) or _safe_val(campaign_cfg.get("product_info"))
    brand = _safe_val(campaign_cfg.get("brand_name")) or "our team"
    cta = _safe_val(campaign_cfg.get("cta")) or "Reply to arrange a discussion."
    offer = _safe_val(campaign_cfg.get("main_offer"))

    greeting = f"Hi {first_name}," if first_name else "Hello,"
    mid = f"thank you for your interest in {interest}." if interest else f"greetings from {brand}."
    parts = [greeting, mid]
    if offer:
        parts.append(offer + ".")
    parts.append(cta)
    if campaign_cfg.get("message_category", "promotional") == "promotional":
        parts.append("Reply STOP to opt out.")
    text = " ".join(parts)
    warnings = []
    if len(text) > 320:
        warnings.append(f"SMS length is {len(text)} chars (exceeds 2 standard GSM segments).")
    if re.search(r"\{\{.*?\}\}|\b(null|undefined)\b", text, re.IGNORECASE):
        warnings.append("Broken variable detected in SMS.")
    return {"body_text": text, "char_count": len(text), "warnings": warnings}


def render_whatsapp_template_message(customer: dict[str, Any], campaign_cfg: dict[str, Any]) -> dict[str, Any]:
    first_name = _safe_val(customer.get("first_name")) or "Customer"
    interest = _safe_val(customer.get("product_interest")) or _safe_val(campaign_cfg.get("product_info")) or "our services"
    company = _safe_val(customer.get("company_name"))
    cta = _safe_val(campaign_cfg.get("cta")) or "Reply YES to connect"
    tpl_name = _safe_val(campaign_cfg.get("whatsapp_template_name")) or "unselected_template"

    variables = [first_name, interest]
    if company:
        variables.append(company)
    preview = (
        f"[WhatsApp Template: {tpl_name}]\n"
        f"Hi {first_name}, thanks for your interest in {interest}"
        + (f" for {company}" if company else "")
        + f". {cta}. (Reply STOP to opt out)"
    )
    return {
        "template_name": tpl_name,
        "variables": variables,
        "body_text": preview,
    }
