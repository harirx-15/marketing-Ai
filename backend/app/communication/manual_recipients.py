from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any
from sqlalchemy.orm import Session

from app.communication.contact_importer import normalize_email
from app.models.models import (
    CommunicationAuditLog,
    ConsentRecord,
    CustomerContact,
    SuppressionEntry,
)


def parse_manual_email_input(raw_text: str) -> list[dict[str, str]]:
    """Parse single, comma, semicolon, newline, or 'Name <email>' entries."""
    if not raw_text or not raw_text.strip():
        return []
    tokens = re.split(r"[\n,;]+", raw_text.strip())
    parsed: list[dict[str, str]] = []
    for tok in tokens:
        t = tok.strip()
        if not t:
            continue
        name_part = ""
        email_part = t
        m = re.match(r"^(.+?)\s*<([^>]+)>$", t)
        if m:
            name_part = m.group(1).strip().strip('"').strip("'")
            email_part = m.group(2).strip()
        norm_email, is_valid = normalize_email(email_part)
        parsed.append(
            {
                "raw": t,
                "name": name_part,
                "email": norm_email or email_part,
                "is_valid": is_valid,
            }
        )
    return parsed


def preview_and_upsert_manual_recipients(
    db: Session,
    workspace_id: int,
    raw_emails: str,
    full_name: str = "",
    company_name: str = "",
    product_interest: str = "",
    email_consent: str = "unknown",  # opted_in, unknown
    save_contacts: bool = True,
) -> dict[str, Any]:
    entries = parse_manual_email_input(raw_emails)
    suppressed = {
        s.normalized_value
        for s in db.query(SuppressionEntry)
        .filter(
            SuppressionEntry.workspace_id == workspace_id,
            SuppressionEntry.channel.in_(["email", "all"]),
        )
        .all()
    }
    existing_by_email = {
        c.normalized_email: c
        for c in db.query(CustomerContact)
        .filter(CustomerContact.workspace_id == workspace_id, CustomerContact.normalized_email != "")
        .all()
    }

    seen: set[str] = set()
    results: list[dict[str, Any]] = []
    stats = {
        "total_entered": len(entries),
        "valid_emails": 0,
        "invalid_emails": 0,
        "duplicate_emails": 0,
        "suppressed_or_opted_out": 0,
        "eligible_count": 0,
    }

    for idx, item in enumerate(entries):
        addr = item["email"].lower()
        is_valid = bool(item["is_valid"])
        is_dup = is_valid and addr in seen
        if is_valid:
            seen.add(addr)

        if not is_valid:
            stats["invalid_emails"] += 1
            results.append(
                {
                    "contact_id": None,
                    "full_name": item["name"] or (full_name if len(entries) == 1 else ""),
                    "email": item["email"],
                    "company_name": "",
                    "product_interest": "",
                    "consent": "unknown",
                    "consent_status": "unknown",
                    "is_valid": False,
                    "is_duplicate": False,
                    "is_duplicate_in_input": False,
                    "status": "invalid_email",
                    "eligibility_status": "invalid_email",
                    "eligible": False,
                    "reason": "Invalid email format.",
                }
            )
            continue

        stats["valid_emails"] += 1
        if is_dup:
            stats["duplicate_emails"] += 1
            results.append(
                {
                    "contact_id": existing_by_email[addr].id if addr in existing_by_email else None,
                    "full_name": item["name"] or full_name,
                    "email": addr,
                    "company_name": "",
                    "product_interest": "",
                    "consent": "unknown",
                    "consent_status": "unknown",
                    "is_valid": True,
                    "is_duplicate": True,
                    "is_duplicate_in_input": True,
                    "status": "duplicate",
                    "eligibility_status": "duplicate",
                    "eligible": False,
                    "reason": "Duplicate email address in entry.",
                }
            )
            continue

        # Check known contact suppression / opt-out (NEVER bypass!)
        existing = existing_by_email.get(addr)
        is_suppressed = addr in suppressed
        known_consent = "unknown"
        if existing:
            cr = (
                db.query(ConsentRecord)
                .filter(ConsentRecord.contact_id == existing.id, ConsentRecord.channel == "email")
                .first()
            )
            known_consent = cr.status if cr else "unknown"
            if known_consent == "opted_out":
                is_suppressed = True

        if is_suppressed:
            stats["suppressed_or_opted_out"] += 1
            results.append(
                {
                    "contact_id": existing.id if existing else None,
                    "full_name": (existing.full_name if existing else "") or item["name"] or full_name,
                    "email": addr,
                    "company_name": existing.company_name if existing else "",
                    "product_interest": existing.product_interest if existing else "",
                    "consent": known_consent,
                    "consent_status": known_consent,
                    "is_valid": True,
                    "is_duplicate": False,
                    "is_duplicate_in_input": False,
                    "status": "suppressed_or_opted_out",
                    "eligibility_status": "suppressed_or_opted_out",
                    "eligible": False,
                    "reason": "Blocked: contact is unsubscribed or on workspace suppression/do-not-contact list.",
                }
            )
            continue

        effective_name = item["name"] or (full_name.strip() if len(entries) == 1 else "")
        first_name = effective_name.split()[0] if effective_name else ""

        contact_obj = existing
        if save_contacts:
            if contact_obj is None:
                contact_obj = CustomerContact(
                    workspace_id=workspace_id,
                    external_customer_id=f"MANUAL-{addr}",
                    full_name=effective_name,
                    first_name=first_name,
                    email=addr,
                    normalized_email=addr,
                    company_name=company_name.strip() if len(entries) == 1 else "",
                    product_interest=product_interest.strip(),
                    is_valid_email=True,
                )
                db.add(contact_obj)
                db.flush()
                existing_by_email[addr] = contact_obj
                db.add(
                    ConsentRecord(
                        workspace_id=workspace_id,
                        contact_id=contact_obj.id,
                        channel="email",
                        status=email_consent if email_consent in ("opted_in", "opted_out") else "unknown",
                        consent_source="manual_recipient_entry",
                        consent_timestamp=datetime.now(timezone.utc).isoformat() if email_consent == "opted_in" else None,
                    )
                )
            else:
                if effective_name and not contact_obj.full_name:
                    contact_obj.full_name = effective_name
                    contact_obj.first_name = first_name
                if company_name.strip() and len(entries) == 1 and not contact_obj.company_name:
                    contact_obj.company_name = company_name.strip()
                if product_interest.strip() and not contact_obj.product_interest:
                    contact_obj.product_interest = product_interest.strip()
                if email_consent == "opted_in" and known_consent == "unknown":
                    cr = (
                        db.query(ConsentRecord)
                        .filter(ConsentRecord.contact_id == contact_obj.id, ConsentRecord.channel == "email")
                        .first()
                    )
                    if cr:
                        cr.status = "opted_in"
                        cr.consent_source = "manual_recipient_entry"
                        cr.consent_timestamp = datetime.now(timezone.utc).isoformat()
                    else:
                        db.add(
                            ConsentRecord(
                                workspace_id=workspace_id,
                                contact_id=contact_obj.id,
                                channel="email",
                                status="opted_in",
                                consent_source="manual_recipient_entry",
                                consent_timestamp=datetime.now(timezone.utc).isoformat(),
                            )
                        )
                    known_consent = "opted_in"

        final_consent = known_consent if existing and known_consent != "unknown" else email_consent
        is_elig = final_consent == "opted_in"
        if is_elig:
            stats["eligible_count"] += 1

        results.append(
            {
                "contact_id": contact_obj.id if contact_obj else None,
                "full_name": (contact_obj.full_name if contact_obj else "") or effective_name,
                "company_name": (contact_obj.company_name if contact_obj else "") or company_name,
                "product_interest": (contact_obj.product_interest if contact_obj else "") or product_interest,
                "email": addr,
                "is_valid": True,
                "is_duplicate": False,
                "is_duplicate_in_input": False,
                "consent": final_consent,
                "consent_status": final_consent,
                "status": "eligible" if is_elig else "no_consent",
                "eligibility_status": "eligible" if is_elig else "no_consent",
                "eligible": is_elig,
                "reason": "Ready to send" if is_elig else "Requires marketing email consent before promotional send (or use Transactional category).",
            }
        )

    if save_contacts:
        db.add(
            CommunicationAuditLog(
                workspace_id=workspace_id,
                action="manual_recipients_added",
                target_type="contacts",
                summary=f"Processed {len(entries)} manual email(s): {stats['valid_emails']} valid, {stats['suppressed_or_opted_out']} suppressed.",
            )
        )
        db.commit()

    invalid_list = [r["email"] for r in results if not r["is_valid"]]
    duplicate_list = [r["email"] for r in results if r["is_duplicate"]]
    excluded_count = len([r for r in results if r["is_valid"] and not r["is_duplicate"] and not r["eligible"]])

    return {
        "total_parsed": stats["total_entered"],
        "valid_count": stats["valid_emails"],
        "invalid_count": stats["invalid_emails"],
        "duplicate_count": stats["duplicate_emails"],
        "eligible_count": stats["eligible_count"],
        "excluded_count": excluded_count,
        "invalid": invalid_list,
        "duplicates": duplicate_list,
        "stats": stats,
        "recipients": results,
    }
