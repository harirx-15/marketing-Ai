from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from app.analytics.kpi_engine import build_metric_column_map
from app.services.data_quality import _to_numeric_clean


def detect_segmentation_options(df: pd.DataFrame, columns: list[Any]) -> dict[str, Any]:
    metric_map = build_metric_column_map(columns)
    numeric_cols = [c.column_name for c in columns if c.inferred_role == "numeric" and c.column_name in df.columns]
    cat_cols = [c.column_name for c in columns if c.inferred_role == "categorical" and c.column_name in df.columns]

    methods: list[dict[str, Any]] = []
    if metric_map.get("customer_id") and metric_map.get("date") and (metric_map.get("revenue") or metric_map.get("orders")):
        methods.append({"key": "rfm", "label": "RFM Customer Segmentation", "reason": "Customer ID, date, and order/revenue columns detected."})
    if len(numeric_cols) >= 2 and len(df) >= 8:
        methods.append({"key": "kmeans", "label": "K-Means Behavioral Clustering", "reason": f"{len(numeric_cols)} numeric metrics available across {len(df)} records."})
    if cat_cols:
        methods.append({"key": "behavioral", "label": "Attribute / Channel Grouping", "reason": f"Categorical attributes ({', '.join(cat_cols[:3])}) available."})

    return {
        "eligible": len(methods) > 0,
        "recommended_method": methods[0]["key"] if methods else None,
        "methods": methods,
    }


def run_segmentation(
    df: pd.DataFrame,
    columns: list[Any],
    method: str = "auto",
    n_clusters: int = 4,
) -> dict[str, Any]:
    options = detect_segmentation_options(df, columns)
    if not options["eligible"]:
        return {
            "method": "none",
            "segments": [],
            "labeled_records": [],
            "message": "Dataset lacks sufficient numeric or categorical attributes for segmentation.",
        }

    chosen = options["recommended_method"] if method == "auto" else method
    available_keys = {m["key"] for m in options["methods"]}
    if chosen not in available_keys:
        chosen = options["recommended_method"]

    metric_map = build_metric_column_map(columns)

    if chosen == "rfm":
        return _run_rfm_segmentation(df, metric_map)
    if chosen == "kmeans":
        return _run_kmeans_segmentation(df, columns, n_clusters)
    return _run_attribute_segmentation(df, columns, metric_map)


def _run_rfm_segmentation(df: pd.DataFrame, metric_map: dict[str, str]) -> dict[str, Any]:
    cust_col = metric_map["customer_id"]
    date_col = metric_map["date"]
    rev_col = metric_map.get("revenue")

    work = df.copy()
    work["_dt"] = pd.to_datetime(work[date_col], errors="coerce", format="mixed")
    work = work.dropna(subset=["_dt", cust_col])
    if work.empty:
        return {"method": "rfm", "segments": [], "labeled_records": [], "message": "No valid customer dates for RFM."}

    ref_date = work["_dt"].max() + pd.Timedelta(days=1)
    work["_monetary"] = _to_numeric_clean(work[rev_col]).fillna(0.0) if rev_col else 1.0

    rfm = (
        work.groupby(cust_col, as_index=False)
        .agg(
            recency_days=("_dt", lambda s: int((ref_date - s.max()).days)),
            frequency=("_dt", "count"),
            monetary=("_monetary", "sum"),
        )
    )

    r_med = float(rfm["recency_days"].median())
    f_med = float(rfm["frequency"].median())
    m_med = float(rfm["monetary"].median())

    def label_customer(row: pd.Series) -> str:
        rec = row["recency_days"]
        freq = row["frequency"]
        mon = row["monetary"]
        if rec <= r_med and freq >= max(2, f_med) and mon >= m_med:
            return "High-Value Champions"
        if freq >= max(2, f_med) and rec <= r_med * 1.5:
            return "Loyal Customers"
        if rec <= r_med and freq == 1:
            return "New / Potential Repeat Buyers"
        if rec > r_med * 1.5 and mon >= m_med:
            return "At-Risk High-Value"
        return "Inactive / Low-Engagement"

    rfm["segment"] = rfm.apply(label_customer, axis=1)
    total = max(len(rfm), 1)
    segments = []
    interpretations = {
        "High-Value Champions": ("Recent, frequent buyers generating above-median revenue.", ["Invite to VIP loyalty/referral program", "Offer early access to new releases"]),
        "Loyal Customers": ("Consistent repeat purchasers forming the core retention base.", ["Cross-sell complementary product categories", "Maintain steady lifecycle touchpoints"]),
        "New / Potential Repeat Buyers": ("Recently acquired first-time buyers with repeat potential.", ["Trigger onboarding & second-purchase incentive workflow", "Collect product feedback"]),
        "At-Risk High-Value": ("Previously strong spenders who have not purchased recently.", ["Launch win-back campaign with personalized offer", "Assign priority outreach"]),
        "Inactive / Low-Engagement": ("Long recency and low purchase frequency.", ["Run low-cost automated re-engagement test before suppressing"]),
    }

    for seg_name, grp in rfm.groupby("segment"):
        interp, actions = interpretations.get(str(seg_name), ("Customer cohort grouped by RFM behavior.", ["Monitor cohort retention."]))
        segments.append(
            {
                "segment_name": str(seg_name),
                "segment_size": int(len(grp)),
                "pct_of_total": round(len(grp) / total * 100.0, 1),
                "characteristics": {
                    "avg_recency_days": round(float(grp["recency_days"].mean()), 1),
                    "avg_frequency": round(float(grp["frequency"].mean()), 2),
                    "avg_monetary": round(float(grp["monetary"].mean()), 2),
                    "total_revenue": round(float(grp["monetary"].sum()), 2),
                },
                "interpretation": interp,
                "recommended_actions": actions,
            }
        )

    segments.sort(key=lambda s: s["characteristics"]["total_revenue"], reverse=True)
    records = rfm.head(500).to_dict(orient="records")
    return {"method": "rfm", "segments": segments, "labeled_records": records, "message": f"Segmented {len(rfm)} unique customers using RFM analysis."}


def _run_kmeans_segmentation(df: pd.DataFrame, columns: list[Any], n_clusters: int) -> dict[str, Any]:
    num_cols = [c.column_name for c in columns if c.inferred_role == "numeric" and c.column_name in df.columns][:6]
    work = df.copy()
    feat_df = pd.DataFrame({c: _to_numeric_clean(work[c]) for c in num_cols})
    feat_df = feat_df.fillna(feat_df.median(numeric_only=True)).fillna(0.0)

    k = min(n_clusters, max(2, len(feat_df) // 3))
    scaler = StandardScaler()
    X = scaler.fit_transform(feat_df)
    km = KMeans(n_clusters=k, n_init=10, random_state=42)
    labels = km.fit_predict(X)
    work["_cluster"] = labels

    # Rank clusters by composite z-score across selected features
    cluster_scores = {}
    for cid in range(k):
        mask = labels == cid
        cluster_scores[cid] = float(X[mask].mean()) if mask.any() else 0.0
    ranked_cids = [cid for cid, _ in sorted(cluster_scores.items(), key=lambda x: x[1], reverse=True)]
    name_palette = ["High-Value / High-Activity", "Growth / Mid-High Tier", "Emerging / Moderate", "Low-Engagement / Baseline", "Niche Cohort A", "Niche Cohort B", "Niche Cohort C", "Niche Cohort D"]
    cid_to_name = {cid: name_palette[idx] for idx, cid in enumerate(ranked_cids)}
    work["segment"] = work["_cluster"].map(cid_to_name)

    total = max(len(work), 1)
    segments = []
    for seg_name, grp in work.groupby("segment"):
        chars = {}
        for c in num_cols[:4]:
            chars[f"avg_{c}"] = round(float(_to_numeric_clean(grp[c]).mean()), 2)
        is_top = seg_name == name_palette[0]
        segments.append(
            {
                "segment_name": str(seg_name),
                "segment_size": int(len(grp)),
                "pct_of_total": round(len(grp) / total * 100.0, 1),
                "characteristics": chars,
                "interpretation": f"K-Means cluster across {', '.join(num_cols[:4])} ({'top composite intensity' if is_top else 'distinct behavioral profile'}).",
                "recommended_actions": (
                    ["Prioritize budget/retention investments on this high-performing cluster.", "Analyze common channels/attributes inside this group."]
                    if is_top
                    else ["Test targeted creative or offer adjustments to lift conversion intensity."]
                ),
            }
        )
    segments.sort(key=lambda s: s["segment_size"], reverse=True)
    export_cols = [c for c in work.columns if c != "_cluster"]
    records = work[export_cols].head(500).fillna("").to_dict(orient="records")
    return {"method": "kmeans", "segments": segments, "labeled_records": records, "message": f"Grouped {len(work)} records into {k} K-Means behavioral clusters."}


def _run_attribute_segmentation(df: pd.DataFrame, columns: list[Any], metric_map: dict[str, str]) -> dict[str, Any]:
    group_col = metric_map.get("channel") or metric_map.get("segment") or metric_map.get("product_category") or next(
        (c.column_name for c in columns if c.inferred_role == "categorical"), df.columns[0]
    )
    work = df.copy()
    work["segment"] = work[group_col].fillna("Unknown").astype(str)
    total = max(len(work), 1)
    num_cols = [c.column_name for c in columns if c.inferred_role == "numeric" and c.column_name in work.columns][:3]
    segments = []
    for seg_name, grp in work.groupby("segment"):
        chars = {f"avg_{c}": round(float(_to_numeric_clean(grp[c]).mean()), 2) for c in num_cols}
        segments.append(
            {
                "segment_name": str(seg_name),
                "segment_size": int(len(grp)),
                "pct_of_total": round(len(grp) / total * 100.0, 1),
                "characteristics": chars,
                "interpretation": f"Cohort segmented by '{group_col}' = '{seg_name}'.",
                "recommended_actions": [f"Tailor messaging and offers specifically for '{seg_name}'."],
            }
        )
    segments.sort(key=lambda s: s["segment_size"], reverse=True)
    return {"method": "behavioral", "segments": segments[:15], "labeled_records": work.head(500).fillna("").to_dict(orient="records"), "message": f"Segmented records by '{group_col}'."}
