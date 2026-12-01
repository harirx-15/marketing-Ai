from __future__ import annotations

import json
import re
from typing import Any
import pandas as pd
from sqlalchemy.orm import Session

from app.analytics.kpi_engine import build_metric_column_map
from app.models.models import (
    CommunicationAuditLog,
    ConsentRecord,
    CustomerContact,
    Dataset,
    DatasetColumn,
    SuppressionEntry,
)
from app.services.data_quality import _to_numeric_clean
from app.services.file_parser import load_dataset_dataframe

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")

COMMUNICATION_TARGET_FIELDS = [
    "lead_name",
    "email",
    "phone",
    "company_name",
    "location",
    "interest",
    "purchase_history",
    "customer_category",
    "lead_status",
    "preferences",
    "previous_interactions",
    "last_purchase_date",
    "follow_up_date",
    "customer_behavior",
    "lead_score",
    "lead_id",
    "email_consent",
    "sms_consent",
    "whatsapp_opt_in",
    "unsubscribe_status",
    "do_not_contact",
    "consent_timestamp",
    "consent_source",
]


def normalize_email(raw: Any) -> tuple[str, bool]:
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return "", False
    val = str(raw).strip()
    if not val or val.lower() in {"nan", "none", "null", "n/a", "-"}:
        return "", False
    norm = val.lower()
    return norm, bool(EMAIL_REGEX.match(norm))


def normalize_phone(raw: Any) -> tuple[str, str, bool]:
    """Return (display_phone, normalized_digits_or_e164, is_valid)."""
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return "", "", False
    val = str(raw).strip()
    if not val or val.lower() in {"nan", "none", "null", "n/a", "-"}:
        return "", "", False
    # Handle float-like phone strings from Excel e.g. '9876543210.0'
    if re.fullmatch(r"\d+\.0", val):
        val = val[:-2]
    digits = re.sub(r"\D+", "", val)
    if len(digits) == 10 and digits[0] in "6789":
        return val, f"+91{digits}", True
    if 10 <= len(digits) <= 15:
        norm = f"+{digits}" if val.startswith("+") or len(digits) > 10 else digits
        return val, norm, True
    return val, digits, False


def _clean_str(raw: Any) -> str:
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return ""
    s = str(raw).strip()
    if s.lower() in {"nan", "none", "null", "undefined"}:
        return ""
    return s


def _parse_consent_value(raw: Any) -> str:
    """Strictly parse explicit consent; never infer consent from mere contact presence."""
    s = _clean_str(raw).lower()
    if not s:
        return "unknown"
    if s in {"1", "true", "yes", "y", "opted_in", "opted-in", "opt_in", "subscribed", "granted", "consented", "active"}:
        return "opted_in"
    if s in {"0", "false", "no", "n", "opted_out", "opted-out", "opt_out", "unsubscribed", "revoked", "denied", "dnc", "suppressed"}:
        return "opted_out"
    return "unknown"


def _is_truthy_flag(raw: Any) -> bool:
    s = _clean_str(raw).lower()
    return s in {"1", "true", "yes", "y", "unsubscribed", "opted_out", "dnc", "dnd", "suppressed"}


def preview_dataset_contacts(
    db: Session,
    dataset: Dataset,
    column_overrides: dict[str, str | None] | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == dataset.id).all()
    metric_map = build_metric_column_map(cols)

    # Apply temporary or preview overrides (canonical_metric -> column_name)
    if column_overrides:
        for metric_key, col_name in column_overrides.items():
            if col_name:
                metric_map[metric_key] = col_name
            elif metric_key in metric_map:
                metric_map.pop(metric_key, None)

    df = load_dataset_dataframe(dataset.stored_path, dataset.cleaned_path, dataset.file_format, use_cleaned=True)

    # Existing suppressed values in workspace
    suppressed_rows = (
        db.query(SuppressionEntry)
        .filter(SuppressionEntry.workspace_id == dataset.workspace_id)
        .all()
    )
    suppressed_set = {(s.channel, s.normalized_value) for s in suppressed_rows}

    seen_emails: set[str] = set()
    seen_phones: set[str] = set()
    previews: list[dict[str, Any]] = []
    stats = {
        "total_rows": int(len(df)),
        "valid_emails": 0,
        "invalid_emails": 0,
        "valid_phones": 0,
        "duplicate_contacts": 0,
        "email_eligible": 0,
        "sms_eligible": 0,
        "whatsapp_eligible": 0,
    }

    for idx, row in df.iterrows():
        raw_name = _clean_str(row[metric_map["lead_name"]]) if metric_map.get("lead_name") in df.columns else ""
        first_name = raw_name.split()[0] if raw_name else ""

        norm_email, email_ok = normalize_email(row[metric_map["email"]] if metric_map.get("email") in df.columns else "")
        disp_phone, norm_phone, phone_ok = normalize_phone(row[metric_map["phone"]] if metric_map.get("phone") in df.columns else "")

        if email_ok:
            stats["valid_emails"] += 1
        elif norm_email or metric_map.get("email"):
            stats["invalid_emails"] += 1
        if phone_ok:
            stats["valid_phones"] += 1

        dup_reasons = []
        if norm_email and norm_email in seen_emails:
            dup_reasons.append(f"Duplicate email ({norm_email})")
        if norm_phone and norm_phone in seen_phones:
            dup_reasons.append(f"Duplicate phone ({norm_phone})")
        if norm_email:
            seen_emails.add(norm_email)
        if norm_phone:
            seen_phones.add(norm_phone)
        is_dup = len(dup_reasons) > 0
        if is_dup:
            stats["duplicate_contacts"] += 1

        unsub = _is_truthy_flag(row[metric_map["unsubscribe_status"]]) if metric_map.get("unsubscribe_status") in df.columns else False
        dnc = _is_truthy_flag(row[metric_map["do_not_contact"]]) if metric_map.get("do_not_contact") in df.columns else False

        email_consent = "opted_out" if (unsub or dnc) else (
            _parse_consent_value(row[metric_map["email_consent"]]) if metric_map.get("email_consent") in df.columns else "unknown"
        )
        sms_consent = "opted_out" if dnc else (
            _parse_consent_value(row[metric_map["sms_consent"]]) if metric_map.get("sms_consent") in df.columns else "unknown"
        )
        wa_consent = "opted_out" if dnc else (
            _parse_consent_value(row[metric_map["whatsapp_opt_in"]]) if metric_map.get("whatsapp_opt_in") in df.columns else "unknown"
        )

        is_sup_email = ("email", norm_email) in suppressed_set or ("all", norm_email) in suppressed_set
        is_sup_phone = ("sms", norm_phone) in suppressed_set or ("whatsapp", norm_phone) in suppressed_set or ("all", norm_phone) in suppressed_set

        email_elig = email_ok and not is_dup and not is_sup_email and email_consent == "opted_in"
        sms_elig = phone_ok and not is_dup and not is_sup_phone and sms_consent == "opted_in"
        wa_elig = phone_ok and not is_dup and not is_sup_phone and wa_consent == "opted_in"

        if email_elig:
            stats["email_eligible"] += 1
        if sms_elig:
            stats["sms_eligible"] += 1
        if wa_elig:
            stats["whatsapp_eligible"] += 1

        missing_or_invalid: list[str] = []
        if not raw_name:
            missing_or_invalid.append("Missing customer name")
        if not email_ok:
            missing_or_invalid.append("Missing or invalid email")
        if not phone_ok:
            missing_or_invalid.append("Missing or invalid mobile number")
        if email_consent == "unknown":
            missing_or_invalid.append("Email consent unknown (not inferred)")
        if is_sup_email or is_sup_phone:
            missing_or_invalid.append("On workspace suppression list")

        personalization = {
            "company_name": _clean_str(row[metric_map["company_name"]]) if metric_map.get("company_name") in df.columns else "",
            "location": _clean_str(row[metric_map["location"]]) if metric_map.get("location") in df.columns else "",
            "product_interest": _clean_str(row[metric_map["interest"]]) if metric_map.get("interest") in df.columns else "",
            "lead_status": _clean_str(row[metric_map["lead_status"]]) if metric_map.get("lead_status") in df.columns else "",
            "previous_interactions": _clean_str(row[metric_map["previous_interactions"]]) if metric_map.get("previous_interactions") in df.columns else "",
            "purchase_history": _clean_str(row[metric_map["purchase_history"]]) if metric_map.get("purchase_history") in df.columns else "",
            "last_purchase_date": _clean_str(row[metric_map["last_purchase_date"]]) if metric_map.get("last_purchase_date") in df.columns else "",
            "follow_up_date": _clean_str(row[metric_map["follow_up_date"]]) if metric_map.get("follow_up_date") in df.columns else "",
        }

        if len(previews) < limit:
            previews.append(
                {
                    "row_index": int(idx),
                    "full_name": raw_name,
                    "first_name": first_name,
                    "email": norm_email or _clean_str(row[metric_map["email"]] if metric_map.get("email") in df.columns else ""),
                    "is_valid_email": email_ok,
                    "phone": disp_phone,
                    "normalized_phone": norm_phone,
                    "is_valid_phone": phone_ok,
                    "is_duplicate": is_dup,
                    "duplicate_reason": "; ".join(dup_reasons),
                    "personalization": {k: v for k, v in personalization.items() if v},
                    "consent": {"email": email_consent, "sms": sms_consent, "whatsapp": wa_consent},
                    "eligibility": {"email": email_elig, "sms": sms_elig, "whatsapp": wa_elig},
                    "missing_or_invalid_fields": missing_or_invalid,
                }
            )

    return {
        "dataset_id": dataset.id,
        "dataset_name": dataset.name,
        "available_columns": [c.column_name for c in cols],
        "detected_mapping": {k: v for k, v in metric_map.items() if k in COMMUNICATION_TARGET_FIELDS},
        "stats": stats,
        "preview_contacts": previews,
    }


def import_contacts_from_dataset(
    db: Session,
    dataset: Dataset,
    column_overrides: dict[str, str | None] | None = None,
    default_email_consent: str = "unknown",
    default_sms_consent: str = "unknown",
    default_whatsapp_consent: str = "unknown",
    consent_source: str = "dataset_import",
    jurisdiction: str = "IN_DPDP_TRAI",
) -> dict[str, Any]:
    cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == dataset.id).all()
    metric_map = build_metric_column_map(cols)
    if column_overrides:
        for metric_key, col_name in column_overrides.items():
            if col_name:
                metric_map[metric_key] = col_name
            elif metric_key in metric_map:
                metric_map.pop(metric_key, None)

        # Persist user-corrected mapping back onto DatasetColumn rows
        col_by_name = {c.column_name: c for c in cols}
        for metric_key, col_name in column_overrides.items():
            if col_name and col_name in col_by_name:
                col_by_name[col_name].mapped_metric = metric_key
                col_by_name[col_name].mapping_confidence = 1.0

    df = load_dataset_dataframe(dataset.stored_path, dataset.cleaned_path, dataset.file_format, use_cleaned=True)

    existing_contacts = (
        db.query(CustomerContact)
        .filter(CustomerContact.workspace_id == dataset.workspace_id)
        .all()
    )
    by_email = {c.normalized_email: c for c in existing_contacts if c.normalized_email}
    by_phone = {c.normalized_phone: c for c in existing_contacts if c.normalized_phone}

    score_series = _to_numeric_clean(df[metric_map["lead_score"]]) if metric_map.get("lead_score") in df.columns else None

    imported = 0
    updated = 0
    duplicates_skipped = 0
    suppressed_added = 0
    batch_emails: set[str] = set()
    batch_phones: set[str] = set()

    for idx, row in df.iterrows():
        raw_name = _clean_str(row[metric_map["lead_name"]]) if metric_map.get("lead_name") in df.columns else ""
        first_name = raw_name.split()[0] if raw_name else ""
        norm_email, email_ok = normalize_email(row[metric_map["email"]] if metric_map.get("email") in df.columns else "")
        disp_phone, norm_phone, phone_ok = normalize_phone(row[metric_map["phone"]] if metric_map.get("phone") in df.columns else "")

        # Duplicate within current import batch
        dup_in_batch = bool((norm_email and norm_email in batch_emails) or (norm_phone and norm_phone in batch_phones))
        if norm_email:
            batch_emails.add(norm_email)
        if norm_phone:
            batch_phones.add(norm_phone)

        if dup_in_batch:
            duplicates_skipped += 1
            continue

        existing = by_email.get(norm_email) if norm_email else None
        if not existing and norm_phone:
            existing = by_phone.get(norm_phone)

        lead_score_val = float(score_series.iloc[idx]) if (score_series is not None and pd.notna(score_series.iloc[idx])) else None

        fields = {
            "source_dataset_id": dataset.id,
            "external_customer_id": _clean_str(row[metric_map["lead_id"]]) if metric_map.get("lead_id") in df.columns else f"DS{dataset.id}-R{idx+1}",
            "full_name": raw_name,
            "first_name": first_name,
            "email": norm_email or (_clean_str(row[metric_map["email"]]) if metric_map.get("email") in df.columns else ""),
            "normalized_email": norm_email,
            "phone": disp_phone,
            "normalized_phone": norm_phone,
            "company_name": _clean_str(row[metric_map["company_name"]]) if metric_map.get("company_name") in df.columns else "",
            "location": _clean_str(row[metric_map["location"]]) if metric_map.get("location") in df.columns else "",
            "product_interest": _clean_str(row[metric_map["interest"]]) if metric_map.get("interest") in df.columns else "",
            "purchase_history": _clean_str(row[metric_map["purchase_history"]]) if metric_map.get("purchase_history") in df.columns else "",
            "customer_category": _clean_str(row[metric_map["customer_category"]]) if metric_map.get("customer_category") in df.columns else "",
            "lead_status": _clean_str(row[metric_map["lead_status"]]) if metric_map.get("lead_status") in df.columns else "",
            "preferences": _clean_str(row[metric_map["preferences"]]) if metric_map.get("preferences") in df.columns else "",
            "previous_interactions": _clean_str(row[metric_map["previous_interactions"]]) if metric_map.get("previous_interactions") in df.columns else "",
            "last_purchase_date": _clean_str(row[metric_map["last_purchase_date"]]) if metric_map.get("last_purchase_date") in df.columns else None,
            "follow_up_date": _clean_str(row[metric_map["follow_up_date"]]) if metric_map.get("follow_up_date") in df.columns else None,
            "behavior_summary": _clean_str(row[metric_map["customer_behavior"]]) if metric_map.get("customer_behavior") in df.columns else "",
            "lead_score": lead_score_val,
            "is_valid_email": email_ok,
            "is_valid_phone": phone_ok,
        }

        if existing:
            for k, v in fields.items():
                if v not in (None, ""):
                    setattr(existing, k, v)
            contact = existing
            updated += 1
        else:
            contact = CustomerContact(workspace_id=dataset.workspace_id, **fields)
            db.add(contact)
            db.flush()
            if norm_email:
                by_email[norm_email] = contact
            if norm_phone:
                by_phone[norm_phone] = contact
            imported += 1

        # Consent & Suppression handling (explicit only)
        unsub = _is_truthy_flag(row[metric_map["unsubscribe_status"]]) if metric_map.get("unsubscribe_status") in df.columns else False
        dnc = _is_truthy_flag(row[metric_map["do_not_contact"]]) if metric_map.get("do_not_contact") in df.columns else False
        ts_val = _clean_str(row[metric_map["consent_timestamp"]]) if metric_map.get("consent_timestamp") in df.columns else None
        src_val = _clean_str(row[metric_map["consent_source"]]) if metric_map.get("consent_source") in df.columns else consent_source

        ch_statuses = {
            "email": "opted_out" if (unsub or dnc) else (
                _parse_consent_value(row[metric_map["email_consent"]]) if metric_map.get("email_consent") in df.columns else default_email_consent
            ),
            "sms": "opted_out" if dnc else (
                _parse_consent_value(row[metric_map["sms_consent"]]) if metric_map.get("sms_consent") in df.columns else default_sms_consent
            ),
            "whatsapp": "opted_out" if dnc else (
                _parse_consent_value(row[metric_map["whatsapp_opt_in"]]) if metric_map.get("whatsapp_opt_in") in df.columns else default_whatsapp_consent
            ),
        }

        for ch, ch_status in ch_statuses.items():
            rec = (
                db.query(ConsentRecord)
                .filter(ConsentRecord.contact_id == contact.id, ConsentRecord.channel == ch)
                .first()
            )
            if rec:
                if ch_status != "unknown":
                    rec.status = ch_status
                    rec.consent_source = src_val
                    rec.consent_timestamp = ts_val or rec.consent_timestamp
                    rec.jurisdiction = jurisdiction
            else:
                db.add(
                    ConsentRecord(
                        workspace_id=dataset.workspace_id,
                        contact_id=contact.id,
                        channel=ch,
                        status=ch_status,
                        consent_source=src_val,
                        consent_timestamp=ts_val,
                        jurisdiction=jurisdiction,
                    )
                )

        if unsub or dnc:
            reason = "do_not_contact" if dnc else "unsubscribed"
            if norm_email:
                exists_sup = (
                    db.query(SuppressionEntry)
                    .filter(
                        SuppressionEntry.workspace_id == dataset.workspace_id,
                        SuppressionEntry.channel == "email",
                        SuppressionEntry.normalized_value == norm_email,
                    )
                    .first()
                )
                if not exists_sup:
                    db.add(
                        SuppressionEntry(
                            workspace_id=dataset.workspace_id,
                            channel="email",
                            normalized_value=norm_email,
                            reason=reason,
                            notes=f"Imported from dataset '{dataset.name}'",
                        )
                    )
                    suppressed_added += 1
            if dnc and norm_phone:
                exists_sup_p = (
                    db.query(SuppressionEntry)
                    .filter(
                        SuppressionEntry.workspace_id == dataset.workspace_id,
                        SuppressionEntry.channel == "all",
                        SuppressionEntry.normalized_value == norm_phone,
                    )
                    .first()
                )
                if not exists_sup_p:
                    db.add(
                        SuppressionEntry(
                            workspace_id=dataset.workspace_id,
                            channel="all",
                            normalized_value=norm_phone,
                            reason=reason,
                            notes=f"Imported from dataset '{dataset.name}'",
                        )
                    )
                    suppressed_added += 1

    db.add(
        CommunicationAuditLog(
            workspace_id=dataset.workspace_id,
            action="contacts_imported",
            target_type="dataset",
            target_id=str(dataset.id),
            summary=f"Imported {imported} new contact(s), updated {updated}, skipped {duplicates_skipped} duplicate(s), added {suppressed_added} suppression(s).",
            details_json=json.dumps({"dataset_name": dataset.name, "imported": imported, "updated": updated, "duplicates_skipped": duplicates_skipped}),
        )
    )
    db.commit()
    return {
        "imported": imported,
        "updated": updated,
        "duplicates_skipped": duplicates_skipped,
        "suppressed_added": suppressed_added,
    }
