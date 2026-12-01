from __future__ import annotations

import re
from typing import Any
import pandas as pd


# Canonical marketing metrics & dimensions with synonym patterns
METRIC_SYNONYMS: dict[str, list[str]] = {
    "date": ["date", "day", "week", "month", "timestamp", "created_at", "order_date", "post_date", "posting_date", "follow_up_date", "lead_date", "session_date", "sent_date"],
    "campaign_name": ["campaign_name", "campaign", "ad_campaign", "campaign_title", "utm_campaign", "email_campaign"],
    "channel": ["channel", "platform", "traffic_source", "source", "medium", "ad_platform", "marketing_channel", "lead_source", "acquisition_channel"],
    "ad_group": ["ad_group", "adset", "ad_set", "ad_group_name"],
    "impressions": ["impressions", "impr", "views_impr", "ad_impressions"],
    "reach": ["reach", "unique_reach", "people_reached"],
    "clicks": ["clicks", "link_clicks", "ad_clicks", "email_clicks", "total_clicks"],
    "spend": ["spend", "ad_spend", "advertising_cost", "campaign_expense", "total_spend", "cost", "marketing_expenditure", "expenditure", "channel_cost", "budget_spent", "media_spend"],
    "ctr": ["ctr", "click_through_rate", "click_rate"],
    "cpc": ["cpc", "cost_per_click", "avg_cpc"],
    "cpm": ["cpm", "cost_per_mille"],
    "conversions": ["conversions", "conv", "purchases", "total_conversions", "goal_completions", "converted_count"],
    "conversion_rate": ["conversion_rate", "conv_rate", "cvr"],
    "revenue": ["revenue", "sales", "total_revenue", "order_value", "gross_sales", "conversion_value", "income", "gmv"],
    "roas": ["roas", "return_on_ad_spend"],
    "roi": ["roi", "return_on_investment"],
    "leads": ["leads", "lead_count", "total_leads", "new_leads", "inquiries"],
    "cpl": ["cpl", "cost_per_lead"],
    "cac": ["cac", "customer_acquisition_cost", "acquisition_cost"],
    "orders": ["orders", "order_count", "transactions", "num_orders", "purchases_count"],
    "aov": ["aov", "average_order_value", "avg_order_value"],
    "customer_id": ["customer_id", "cust_id", "user_id", "client_id", "buyer_id"],
    "product": ["product", "product_name", "sku", "item", "item_name"],
    "product_category": ["product_category", "category", "department"],
    "repeat_purchases": ["repeat_purchases", "repeat_orders", "is_repeat"],
    "clv": ["clv", "ltv", "customer_lifetime_value", "lifetime_value"],
    "cart_abandonment": ["cart_abandonment", "abandoned_carts", "abandonment_rate"],
    "lead_id": ["lead_id", "prospect_id", "contact_id", "crm_id"],
    "lead_name": ["lead_name", "contact_name", "prospect_name", "full_name", "customer_name", "first_name", "name"],
    "email": ["email", "email_id", "email_address", "e_mail", "e_mail_address", "contact_email", "customer_email", "mail_id", "mail"],
    "phone": ["phone", "phone_number", "mobile", "mobile_number", "telephone", "contact_number", "whatsapp_number"],
    "company_name": ["company", "company_name", "organization", "org_name", "business_name", "account_name"],
    "lead_status": ["lead_status", "customer_status", "status", "stage", "pipeline_stage", "deal_stage"],
    "lead_score": ["lead_score", "score", "intent_score"],
    "conversion_status": ["conversion_status", "converted", "is_converted", "won", "closed_won"],
    "follow_up_date": ["follow_up_date", "next_follow_up", "last_contacted", "followup_date", "last_activity_date"],
    "last_purchase_date": ["last_purchase_date", "last_order_date", "purchase_date", "recent_order_date"],
    "purchase_history": ["purchase_history", "past_orders", "previous_purchases", "order_history", "bought_products"],
    "customer_category": ["customer_category", "customer_type", "account_type", "buyer_type"],
    "preferences": ["preferences", "customer_preferences", "preferred_channel", "communication_preference"],
    "previous_interactions": ["previous_interactions", "last_interaction", "interaction_notes", "enquiry_notes", "notes"],
    "customer_behavior": ["customer_behavior", "customer_behaviour", "behavior", "behaviour", "activity_summary"],
    "email_consent": ["email_consent", "marketing_consent", "email_opt_in", "consent_email", "opt_in"],
    "sms_consent": ["sms_consent", "sms_opt_in", "consent_sms"],
    "whatsapp_opt_in": ["whatsapp_opt_in", "whatsapp_consent", "consent_whatsapp"],
    "unsubscribe_status": ["unsubscribe_status", "unsubscribed", "is_unsubscribed", "opted_out"],
    "do_not_contact": ["do_not_contact", "dnc", "dnd", "suppressed"],
    "consent_timestamp": ["consent_timestamp", "consent_date", "opted_in_at"],
    "consent_source": ["consent_source", "opt_in_source", "consent_method"],
    "budget": ["budget", "deal_value", "estimated_budget", "lead_budget", "monthly_budget"],
    "industry": ["industry", "sector", "vertical"],
    "location": ["location", "region", "country", "city", "state", "geo"],
    "interest": ["interest", "product_interest", "service_interest", "topic"],
    "emails_sent": ["emails_sent", "sent", "total_sent", "delivered_attempts"],
    "delivered": ["delivered", "emails_delivered", "delivered_count"],
    "opens": ["opens", "unique_opens", "email_opens", "open_count"],
    "bounces": ["bounces", "bounced", "hard_bounces"],
    "unsubscribes": ["unsubscribes", "unsubscribed", "opt_outs"],
    "replies": ["replies", "reply_count", "responses"],
    "post_name": ["post_name", "post_title", "post_id", "content_title", "caption"],
    "likes": ["likes", "reactions", "favorites"],
    "comments": ["comments", "comment_count"],
    "shares": ["shares", "reposts", "retweets"],
    "saves": ["saves", "bookmarks"],
    "engagement": ["engagement", "total_engagement", "engagements", "engagement_rate"],
    "followers": ["followers", "follower_count", "audience_size"],
    "video_views": ["video_views", "views", "plays"],
    "sessions": ["sessions", "visits", "total_sessions"],
    "users": ["users", "unique_users", "visitors", "unique_visitors"],
    "page_views": ["page_views", "pageviews", "screen_views"],
    "landing_page": ["landing_page", "entry_page", "page_url", "url"],
    "bounce_rate": ["bounce_rate", "exit_rate"],
    "events": ["events", "event_count", "key_events"],
    "rating": ["rating", "score_rating", "stars", "csat"],
    "nps": ["nps", "net_promoter_score"],
    "feedback_text": ["feedback", "customer_feedback", "review", "comment_text", "survey_response"],
    "sentiment": ["sentiment", "sentiment_label", "sentiment_score"],
    "segment": ["segment", "customer_segment", "audience_segment", "tier"],
}

CANONICAL_METRICS = sorted(METRIC_SYNONYMS.keys())


def _normalize_col(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")


def detect_column_profiles(df: pd.DataFrame) -> list[dict[str, Any]]:
    profiles: list[dict[str, Any]] = []
    for col in df.columns:
        series = df[col]
        null_count = int(series.isna().sum())
        unique_count = int(series.nunique(dropna=True))
        inferred_role, original_dtype = _infer_role_and_dtype(col, series)
        detected_metric, confidence = _match_canonical_metric(col, inferred_role)

        samples = [
            v.isoformat() if isinstance(v, pd.Timestamp) else (float(v) if hasattr(v, "item") and isinstance(v.item(), float) else (int(v) if hasattr(v, "item") and isinstance(v.item(), int) else str(v)))
            for v in series.dropna().head(4).tolist()
        ]
        profiles.append(
            {
                "column_name": str(col),
                "original_dtype": original_dtype,
                "inferred_role": inferred_role,
                "detected_metric": detected_metric,
                "mapped_metric": detected_metric,
                "mapping_confidence": confidence,
                "null_count": null_count,
                "unique_count": unique_count,
                "sample_values": samples,
            }
        )
    return profiles


def _infer_role_and_dtype(col_name: str, series: pd.Series) -> tuple[str, str]:
    norm = _normalize_col(col_name)
    dtype_str = str(series.dtype)

    if pd.api.types.is_bool_dtype(series):
        return "boolean", dtype_str
    if pd.api.types.is_numeric_dtype(series):
        if any(k in norm for k in ("_id", "id_")) or norm == "id":
            return "identifier", dtype_str
        return "numeric", dtype_str
    if pd.api.types.is_datetime64_any_dtype(series):
        return "date", dtype_str

    # Check string series for parseable dates or numeric values stored as strings (e.g., currency)
    non_null = series.dropna().astype(str).str.strip()
    if len(non_null) == 0:
        return "text", dtype_str

    sample = non_null.head(100)
    # Date check
    date_hint = any(k in norm for k in ("date", "time", "day", "month", "created", "updated", "follow"))
    try:
        parsed_dates = pd.to_datetime(sample, errors="coerce", format="mixed")
        valid_ratio = parsed_dates.notna().mean()
        if valid_ratio >= 0.8 and (date_hint or not sample.str.fullmatch(r"\d+").all()):
            return "date", "datetime_string"
    except Exception:
        pass

    # Numeric-in-string check (e.g. "$1,200.50" or "4.5%")
    cleaned_num = sample.str.replace(r"[₹$€£,\s%]", "", regex=True)
    numeric_ratio = pd.to_numeric(cleaned_num, errors="coerce").notna().mean()
    if numeric_ratio >= 0.85:
        return "numeric", "numeric_string"

    if any(k in norm for k in ("email", "phone", "id")) or norm.endswith("_id"):
        return "identifier", dtype_str

    avg_len = sample.str.len().mean()
    if avg_len > 60 or (unique_count_ratio(sample) > 0.85 and avg_len > 25):
        return "text", dtype_str

    if series.nunique(dropna=True) <= max(30, int(len(series) * 0.4)):
        return "categorical", dtype_str

    return "text", dtype_str


def unique_count_ratio(sample: pd.Series) -> float:
    return float(sample.nunique()) / max(len(sample), 1)


def _match_canonical_metric(col_name: str, inferred_role: str) -> tuple[str | None, float]:
    norm = _normalize_col(col_name)

    # Exact synonym match
    for canonical, synonyms in METRIC_SYNONYMS.items():
        if norm in synonyms:
            return canonical, 0.96

    # Partial token match
    best_metric: str | None = None
    best_score = 0.0
    norm_tokens = set(norm.split("_"))
    for canonical, synonyms in METRIC_SYNONYMS.items():
        for syn in synonyms:
            syn_tokens = set(syn.split("_"))
            if syn in norm or norm in syn:
                score = 0.82 if len(syn) >= 4 else 0.7
                if score > best_score:
                    best_score = score
                    best_metric = canonical
            elif norm_tokens & syn_tokens:
                overlap = len(norm_tokens & syn_tokens) / max(len(norm_tokens | syn_tokens), 1)
                if overlap >= 0.5 and overlap * 0.85 > best_score:
                    best_score = round(overlap * 0.85, 2)
                    best_metric = canonical

    # Guard against mapping categorical text as numeric metrics or vice versa
    if best_metric in {"spend", "revenue", "impressions", "clicks", "conversions", "leads", "orders"} and inferred_role not in {"numeric"}:
        return None, 0.0
    if best_metric == "date" and inferred_role != "date":
        # Allow follow_up_date if string date, otherwise skip
        return None, 0.0

    if best_metric and best_score >= 0.6:
        return best_metric, round(best_score, 2)

    if inferred_role == "date" and "follow" not in norm:
        return "date", 0.75

    return None, 0.0
