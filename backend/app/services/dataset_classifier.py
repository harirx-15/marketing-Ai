from __future__ import annotations

from typing import Any


DATASET_CATEGORIES: dict[str, dict[str, Any]] = {
    "digital_advertising": {
        "label": "Digital Advertising",
        "signals": {"impressions", "clicks", "spend", "ctr", "cpc", "cpm", "roas", "campaign_name", "ad_group"},
        "min_hits": 2,
    },
    "crm_leads": {
        "label": "CRM & Lead Generation",
        "signals": {"lead_id", "lead_name", "lead_status", "lead_score", "follow_up_date", "conversion_status", "budget", "email", "phone", "interest"},
        "min_hits": 2,
    },
    "email_marketing": {
        "label": "Email Marketing",
        "signals": {"emails_sent", "delivered", "opens", "bounces", "unsubscribes", "replies"},
        "min_hits": 2,
    },
    "ecommerce_sales": {
        "label": "E-commerce & Sales",
        "signals": {"orders", "product", "product_category", "aov", "customer_id", "repeat_purchases", "clv", "cart_abandonment", "revenue"},
        "min_hits": 2,
    },
    "social_media": {
        "label": "Social Media Marketing",
        "signals": {"post_name", "reach", "likes", "comments", "shares", "saves", "followers", "video_views", "engagement"},
        "min_hits": 2,
    },
    "website_analytics": {
        "label": "Website Analytics",
        "signals": {"sessions", "users", "page_views", "landing_page", "bounce_rate", "events"},
        "min_hits": 2,
    },
    "customer_feedback": {
        "label": "Customer Research & Feedback",
        "signals": {"rating", "nps", "feedback_text", "sentiment"},
        "min_hits": 1,
    },
    "marketing_budget_roi": {
        "label": "Marketing Budget & ROI",
        "signals": {"spend", "revenue", "leads", "conversions", "cpl", "cac", "roi", "roas", "channel"},
        "min_hits": 3,
    },
    "general_marketing": {
        "label": "General / Custom Marketing Dataset",
        "signals": set(),
        "min_hits": 0,
    },
}


def classify_dataset(column_profiles: list[dict[str, Any]]) -> tuple[str, float, str]:
    mapped = {
        p.get("mapped_metric") or p.get("detected_metric")
        for p in column_profiles
        if p.get("mapped_metric") or p.get("detected_metric")
    }

    scores: list[tuple[str, int, list[str]]] = []
    for cat_key, meta in DATASET_CATEGORIES.items():
        if cat_key == "general_marketing":
            continue
        matched = sorted(mapped & meta["signals"])
        if len(matched) >= meta["min_hits"]:
            # Weight stronger specialized matches
            scores.append((cat_key, len(matched), matched))

    if not scores:
        return (
            "general_marketing",
            0.55,
            "No specialized marketing schema matched strongly; using General-Purpose Marketing Analysis mode.",
        )

    # Disambiguate digital_advertising vs marketing_budget_roi
    scores.sort(key=lambda x: x[1], reverse=True)
    best_cat, best_count, best_matched = scores[0]
    if best_cat == "marketing_budget_roi" and {"impressions", "clicks"}.issubset(mapped):
        best_cat = "digital_advertising"
        best_matched = sorted(mapped & DATASET_CATEGORIES["digital_advertising"]["signals"])
        best_count = len(best_matched)

    confidence = min(0.97, round(0.55 + 0.09 * best_count, 2))
    label = DATASET_CATEGORIES[best_cat]["label"]
    rationale = f"Classified as {label} based on detected columns: {', '.join(best_matched)}."
    return best_cat, confidence, rationale
