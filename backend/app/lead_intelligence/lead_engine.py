from __future__ import annotations

from datetime import datetime
from typing import Any
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score
from sklearn.preprocessing import StandardScaler

from app.analytics.kpi_engine import _is_truthy_conversion, build_metric_column_map
from app.services.data_quality import _to_numeric_clean


def is_lead_dataset(category: str, metric_map: dict[str, str]) -> tuple[bool, str]:
    if category == "crm_leads":
        return True, "Dataset classified as CRM & Lead Generation."
    lead_signals = {
        "lead_id",
        "lead_name",
        "lead_status",
        "lead_score",
        "follow_up_date",
        "conversion_status",
        "previous_interactions",
        "email",
        "phone",
    }
    matched = sorted(set(metric_map.keys()) & lead_signals)
    if len(matched) >= 2 and ({"lead_status", "lead_score", "follow_up_date", "lead_id", "previous_interactions"} & set(matched)):
        return True, f"Lead-level fields detected: {', '.join(matched)}."
    return False, (
        "This dataset does not contain individual lead-level records (e.g., lead name/ID, lead status, follow-up date, or contact fields). "
        "Upload or select a CRM/Lead dataset, or map lead columns in Universal Data Lab."
    )


def score_and_analyze_leads(
    df: pd.DataFrame,
    columns: list[Any],
    category: str,
    hot_threshold: float = 75.0,
    warm_threshold: float = 45.0,
) -> dict[str, Any]:
    metric_map = build_metric_column_map(columns)
    applicable, reason = is_lead_dataset(category, metric_map)
    if not applicable:
        return {
            "applicable": False,
            "reason": reason,
            "scoring_method": "none",
            "leads": [],
            "summary": {},
            "source_analysis": [],
            "rescue_opportunities": [],
        }

    work = df.copy().reset_index(drop=True)
    # Reference date for overdue calculation: latest date in dataset or today
    ref_date = pd.Timestamp.today().normalize()
    fup_col = metric_map.get("follow_up_date") or metric_map.get("date")
    if fup_col and fup_col in work.columns:
        parsed_fup = pd.to_datetime(work[fup_col], errors="coerce", format="mixed")
        if parsed_fup.notna().any():
            max_dt = parsed_fup.max()
            if max_dt > ref_date:
                ref_date = max_dt

    budget_series = _to_numeric_clean(work[metric_map["budget"]]) if metric_map.get("budget") in work.columns else None
    budget_median = float(budget_series.median()) if (budget_series is not None and budget_series.notna().any()) else None
    existing_score_series = _to_numeric_clean(work[metric_map["lead_score"]]) if metric_map.get("lead_score") in work.columns else None

    # Optional ML conversion model when sufficient labeled examples exist
    ml_probs: np.ndarray | None = None
    scoring_method = "rule_based"
    ml_notes = "Using transparent rule-based lead scoring (no sufficient binary conversion labels for ML training)."

    conv_col = metric_map.get("conversion_status")
    if conv_col and conv_col in work.columns and len(work) >= 25:
        y = _is_truthy_conversion(work[conv_col]).astype(int).values
        if y.sum() >= 5 and (len(y) - y.sum()) >= 5:
            feat_parts = []
            if budget_series is not None:
                feat_parts.append(budget_series.fillna(budget_series.median()).rename("budget"))
            if existing_score_series is not None:
                feat_parts.append(existing_score_series.fillna(existing_score_series.median()).rename("lead_score"))
            for cat_key in ("channel", "lead_status", "industry", "interest"):
                c = metric_map.get(cat_key)
                if c and c in work.columns and work[c].nunique() <= 20:
                    dummies = pd.get_dummies(work[c].fillna("Unknown").astype(str), prefix=cat_key, drop_first=False)
                    feat_parts.append(dummies)
            if feat_parts:
                X_df = pd.concat(feat_parts, axis=1).astype(float)
                X_scaled = StandardScaler().fit_transform(X_df)
                clf = LogisticRegression(max_iter=500, random_state=42)
                try:
                    cv_acc = float(cross_val_score(clf, X_scaled, y, cv=min(5, int(min(y.sum(), (1 - y).sum())))).mean())
                    clf.fit(X_scaled, y)
                    ml_probs = clf.predict_proba(X_scaled)[:, 1]
                    scoring_method = "ml_logistic"
                    ml_notes = f"Trained Logistic Regression on {len(work)} labeled leads ({int(y.sum())} converted); CV accuracy: {cv_acc * 100:.1f}%."
                except Exception:
                    ml_probs = None

    leads_out: list[dict[str, Any]] = []
    rescue_list: list[dict[str, Any]] = []

    for idx, row in work.iterrows():
        reasons: list[str] = []
        rule_score = 20.0

        # 1. Budget contribution
        budget_val: float | None = None
        if budget_series is not None and pd.notna(budget_series.iloc[idx]):
            budget_val = float(budget_series.iloc[idx])
            if budget_median and budget_val >= budget_median * 1.25:
                rule_score += 28
                reasons.append(f"High budget ({budget_val:,.0f}, above median {budget_median:,.0f}) (+28)")
            elif budget_median and budget_val >= budget_median * 0.75:
                rule_score += 16
                reasons.append(f"Moderate budget ({budget_val:,.0f}) (+16)")
            else:
                rule_score += 6
                reasons.append("Lower budget tier (+6)")

        # 2. Lead status contribution
        status_val = str(row[metric_map["lead_status"]]).strip() if metric_map.get("lead_status") in work.columns and pd.notna(row[metric_map["lead_status"]]) else ""
        st_lower = status_val.lower()
        if any(k in st_lower for k in ("qualified", "proposal", "demo", "negotiation", "hot", "sql")):
            rule_score += 25
            reasons.append(f"High-intent stage '{status_val}' (+25)")
        elif any(k in st_lower for k in ("contacted", "engaged", "mql", "warm", "interested")):
            rule_score += 15
            reasons.append(f"Active engagement stage '{status_val}' (+15)")
        elif any(k in st_lower for k in ("lost", "unqualified", "spam", "cold", "closed_lost")):
            rule_score -= 15
            reasons.append(f"Negative/closed status '{status_val}' (-15)")
        elif status_val:
            rule_score += 8
            reasons.append(f"Lead status '{status_val}' (+8)")

        # 3. Existing CRM score signal
        if existing_score_series is not None and pd.notna(existing_score_series.iloc[idx]):
            raw_s = float(existing_score_series.iloc[idx])
            norm_s = raw_s if raw_s <= 100 else 100.0
            contrib = round(norm_s * 0.18, 1)
            rule_score += contrib
            reasons.append(f"Existing CRM score {raw_s:.0f} (+{contrib})")

        # 4. Channel / source signal
        source_val = str(row[metric_map["channel"]]).strip() if metric_map.get("channel") in work.columns and pd.notna(row[metric_map["channel"]]) else ""
        src_lower = source_val.lower()
        if any(k in src_lower for k in ("referral", "organic", "direct", "demo", "inbound")):
            rule_score += 10
            reasons.append(f"High-converting source '{source_val}' (+10)")
        elif source_val:
            rule_score += 5
            reasons.append(f"Source '{source_val}' (+5)")

        # 5. Contact completeness
        email_val = str(row[metric_map["email"]]).strip() if metric_map.get("email") in work.columns and pd.notna(row[metric_map["email"]]) else ""
        phone_val = str(row[metric_map["phone"]]).strip() if metric_map.get("phone") in work.columns and pd.notna(row[metric_map["phone"]]) else ""
        if email_val and phone_val:
            rule_score += 8
            reasons.append("Complete contact details (email + phone) (+8)")
        elif email_val or phone_val:
            rule_score += 4
            reasons.append("Partial contact details (+4)")

        rule_score = round(float(np.clip(rule_score, 0.0, 100.0)), 1)
        conv_prob = round(float(ml_probs[idx]) * 100.0, 1) if ml_probs is not None else None
        final_score = round(0.5 * rule_score + 0.5 * conv_prob, 1) if conv_prob is not None else rule_score

        tier = "Hot" if final_score >= hot_threshold else ("Warm" if final_score >= warm_threshold else "Cold")

        # Follow-up & Lead Rescue detection
        fup_str: str | None = None
        is_overdue = False
        days_since_fup: int | None = None
        if metric_map.get("follow_up_date") in work.columns and pd.notna(row[metric_map["follow_up_date"]]):
            dt = pd.to_datetime(row[metric_map["follow_up_date"]], errors="coerce", format="mixed")
            if pd.notna(dt):
                fup_str = dt.strftime("%Y-%m-%d")
                days_since_fup = int((ref_date - dt).days)
                if dt < ref_date and "converted" not in st_lower and "won" not in st_lower and "lost" not in st_lower:
                    is_overdue = True

        is_converted = False
        if conv_col and conv_col in work.columns:
            is_converted = bool(_is_truthy_conversion(pd.Series([row[conv_col]])).iloc[0])

        rescue_reasons: list[str] = []
        if not is_converted and "lost" not in st_lower and "not interested" not in st_lower:
            if tier == "Hot" and not fup_str:
                rescue_reasons.append("High-scoring lead has no scheduled follow-up date.")
            if is_overdue and final_score >= warm_threshold:
                rescue_reasons.append(f"Follow-up overdue (scheduled {fup_str}).")
            if any(k in st_lower for k in ("demo", "proposal", "qualified", "engaged", "interested")) and not is_converted:
                rescue_reasons.append(f"Interested/engaged stage ('{status_val}') without recorded conversion.")
            if days_since_fup is not None and days_since_fup >= 14:
                rescue_reasons.append(f"Lead inactive for {days_since_fup} days since last follow-up.")
            if budget_val and budget_median and budget_val >= budget_median * 1.4 and is_overdue:
                rescue_reasons.append("High-budget prospect with overdue follow-up.")

        rescue_flag = len(rescue_reasons) > 0
        priority = "high" if (tier == "Hot" or (is_overdue and final_score >= warm_threshold)) else ("medium" if rescue_flag else "low")
        if is_overdue and email_val:
            recommended_action = "Send immediate follow-up email and schedule a discovery call."
        elif rescue_flag and phone_val:
            recommended_action = "Send concise WhatsApp/phone check-in and assign follow-up task."
        elif rescue_flag:
            recommended_action = "Assign follow-up task and verify contact details."
        else:
            recommended_action = "Monitor via standard nurturing cadence."

        def _safe_field(key: str) -> str:
            c_name = metric_map.get(key)
            if not c_name or c_name not in work.columns or pd.isna(row[c_name]):
                return ""
            val = str(row[c_name]).strip()
            return "" if val.lower() in {"nan", "none", "null", "undefined"} else val

        lead_id_val = _safe_field("lead_id") or f"LEAD-{idx + 1}"
        lead_name_val = _safe_field("lead_name") or f"Lead #{idx + 1}"
        company_val = _safe_field("company_name")
        last_int_val = _safe_field("previous_interactions")

        item = {
            "external_lead_id": lead_id_val,
            "lead_name": lead_name_val,
            "email": "" if email_val.lower() in {"nan", "none", "null"} else email_val,
            "phone": "" if phone_val.lower() in {"nan", "none", "null"} else phone_val,
            "company_name": company_val,
            "last_interaction": last_int_val,
            "source": source_val or "Unknown",
            "status": status_val or "Unknown",
            "industry": _safe_field("industry"),
            "location": _safe_field("location"),
            "budget": budget_val,
            "interest": _safe_field("interest"),
            "score": final_score,
            "tier": tier,
            "priority": priority,
            "rescue_status": "pending",
            "recommended_action": recommended_action,
            "notes": "",
            "conversion_probability": conv_prob,
            "scoring_method": scoring_method,
            "score_reasons": reasons,
            "follow_up_date": fup_str,
            "is_overdue": is_overdue,
            "rescue_flag": rescue_flag,
            "rescue_reason": " ".join(rescue_reasons),
            "is_converted": is_converted,
        }
        leads_out.append(item)
        if rescue_flag:
            rescue_list.append(item)

    leads_out.sort(key=lambda x: x["score"], reverse=True)
    rescue_list.sort(key=lambda x: x["score"], reverse=True)

    # Source analysis
    leads_df = pd.DataFrame(leads_out)
    source_analysis = []
    for src, grp in leads_df.groupby("source"):
        source_analysis.append(
            {
                "source": str(src),
                "total_leads": int(len(grp)),
                "hot_leads": int((grp["tier"] == "Hot").sum()),
                "avg_score": round(float(grp["score"].mean()), 1),
                "conversion_rate_pct": round(float(grp["is_converted"].mean()) * 100.0, 1) if conv_col else None,
            }
        )
    source_analysis.sort(key=lambda x: x["avg_score"], reverse=True)

    tier_counts = leads_df["tier"].value_counts().to_dict()
    return {
        "applicable": True,
        "reason": reason,
        "scoring_method": scoring_method,
        "scoring_notes": ml_notes,
        "summary": {
            "total_leads": len(leads_out),
            "hot_count": int(tier_counts.get("Hot", 0)),
            "warm_count": int(tier_counts.get("Warm", 0)),
            "cold_count": int(tier_counts.get("Cold", 0)),
            "avg_score": round(float(leads_df["score"].mean()), 1),
            "overdue_followups": int(leads_df["is_overdue"].sum()),
            "rescue_candidates": len(rescue_list),
        },
        "source_analysis": source_analysis,
        "leads": leads_out,
        "rescue_opportunities": rescue_list,
    }


def draft_lead_follow_up_message(lead: dict[str, Any], channel: str = "email", tone: str = "consultative") -> dict[str, str]:
    raw_name = (lead.get("lead_name") or "").strip()
    first_name = raw_name.split()[0] if raw_name and raw_name.lower() not in {"nan", "none", "null"} else ""
    greeting = f"Hi {first_name}," if first_name else "Hello,"
    interest = (lead.get("interest") or "").strip()
    company = (lead.get("company_name") or "").strip()
    last_int = (lead.get("last_interaction") or "").strip()
    status = (lead.get("status") or "").strip()

    subject = f"Following up on your {interest} enquiry" if interest else "Following up on your enquiry"
    if channel == "whatsapp":
        parts = [greeting]
        if interest:
            parts.append(f"thank you for your interest in {interest}.")
        else:
            parts.append("hope you are doing well.")
        if last_int:
            parts.append(f"Following up on your earlier interaction ({last_int})" + (f" for {company}" if company else "") + ".")
        elif company:
            parts.append(f"I wanted to check whether you need any additional information for {company}.")
        parts.append("Would you be available for a short discussion this week?")
        body = " ".join(parts)
    else:
        lines = [greeting]
        if interest:
            lines.append(f"Thank you for showing interest in our {interest} solutions.")
        if last_int:
            lines.append(
                f"I wanted to follow up on your earlier interaction ({last_int})"
                + (f" for {company}" if company else "")
                + " and see if you need any additional details."
            )
        elif status and status.lower() not in {"unknown", ""}:
            lines.append(
                f"I am reaching out regarding your {status} enquiry"
                + (f" for {company}" if company else "")
                + " to share next steps."
            )
        else:
            lines.append("Our team would be happy to assist you with the next steps.")
        lines.append("Would you be available for a short discussion this week?")
        lines.append("Best regards,\nMarketing Team")
        body = "\n\n".join(lines)

    return {
        "subject": subject,
        "body": body,
        "approval_notice": "Draft generated for human review. External delivery is NOT automatic without explicit user approval and a configured provider.",
    }
