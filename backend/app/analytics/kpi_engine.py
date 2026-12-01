from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd

from app.services.data_quality import _to_numeric_clean


def build_metric_column_map(columns: list[Any]) -> dict[str, str]:
    """Return mapping of canonical_metric -> actual DataFrame column name."""
    metric_map: dict[str, str] = {}
    for col in columns:
        metric = getattr(col, "mapped_metric", None) or getattr(col, "detected_metric", None)
        col_name = getattr(col, "column_name", None)
        if metric and col_name and metric not in metric_map:
            metric_map[metric] = col_name
    return metric_map


def apply_filters(
    df: pd.DataFrame,
    metric_map: dict[str, str],
    date_from: str | None = None,
    date_to: str | None = None,
    filters: dict[str, str] | None = None,
) -> pd.DataFrame:
    filtered = df.copy()
    date_col = metric_map.get("date")
    if date_col and date_col in filtered.columns and (date_from or date_to):
        parsed = pd.to_datetime(filtered[date_col], errors="coerce", format="mixed")
        if date_from:
            dt_from = pd.to_datetime(date_from, errors="coerce")
            if pd.notna(dt_from):
                filtered = filtered[parsed >= dt_from]
                parsed = parsed.loc[filtered.index]
        if date_to:
            dt_to = pd.to_datetime(date_to, errors="coerce")
            if pd.notna(dt_to):
                filtered = filtered[parsed <= dt_to]

    if filters:
        for col_name, val in filters.items():
            if val and val != "ALL" and col_name in filtered.columns:
                filtered = filtered[filtered[col_name].astype(str) == str(val)]

    return filtered


def _num_series(df: pd.DataFrame, col_name: str | None) -> pd.Series | None:
    if not col_name or col_name not in df.columns:
        return None
    return _to_numeric_clean(df[col_name])


def _is_truthy_conversion(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return series.fillna(0) > 0
    lower = series.astype(str).str.strip().str.lower()
    return lower.isin({"1", "true", "yes", "y", "converted", "won", "closed won", "closed_won", "purchased"})


def compute_universal_analytics(
    df: pd.DataFrame,
    columns: list[Any],
    category: str,
    currency: str = "INR",
    date_from: str | None = None,
    date_to: str | None = None,
    filters: dict[str, str] | None = None,
) -> dict[str, Any]:
    metric_map = build_metric_column_map(columns)
    filtered = apply_filters(df, metric_map, date_from=date_from, date_to=date_to, filters=filters)

    # Available filter dimensions from categorical columns
    available_filters: dict[str, list[str]] = {}
    for col in columns:
        col_name = col.column_name
        if col.inferred_role == "categorical" and col_name in df.columns:
            uniq = sorted(df[col_name].dropna().astype(str).unique().tolist())
            if 1 < len(uniq) <= 40:
                available_filters[col_name] = uniq

    if filtered.empty:
        return {
            "row_count": 0,
            "currency": currency,
            "category": category,
            "metric_map": metric_map,
            "kpis": [],
            "unavailable_metrics": [{"metric": "All", "reason": "No rows match the selected filters."}],
            "trends": [],
            "campaign_comparison": [],
            "channel_comparison": [],
            "funnel": [],
            "correlations": [],
            "anomalies": [],
            "period_comparison": None,
            "general_summary": {},
            "available_filters": available_filters,
        }

    # Numeric helper sums
    spend_s = _num_series(filtered, metric_map.get("spend"))
    rev_s = _num_series(filtered, metric_map.get("revenue"))
    impr_s = _num_series(filtered, metric_map.get("impressions"))
    reach_s = _num_series(filtered, metric_map.get("reach"))
    clicks_s = _num_series(filtered, metric_map.get("clicks"))
    conv_s = _num_series(filtered, metric_map.get("conversions"))
    leads_s = _num_series(filtered, metric_map.get("leads"))
    orders_s = _num_series(filtered, metric_map.get("orders"))
    sessions_s = _num_series(filtered, metric_map.get("sessions"))
    users_s = _num_series(filtered, metric_map.get("users"))
    sent_s = _num_series(filtered, metric_map.get("emails_sent"))
    deliv_s = _num_series(filtered, metric_map.get("delivered"))
    opens_s = _num_series(filtered, metric_map.get("opens"))
    likes_s = _num_series(filtered, metric_map.get("likes"))
    comments_s = _num_series(filtered, metric_map.get("comments"))
    shares_s = _num_series(filtered, metric_map.get("shares"))
    saves_s = _num_series(filtered, metric_map.get("saves"))
    eng_s = _num_series(filtered, metric_map.get("engagement"))

    total_spend = float(spend_s.sum()) if spend_s is not None else None
    total_revenue = float(rev_s.sum()) if rev_s is not None else None
    total_impr = float(impr_s.sum()) if impr_s is not None else None
    total_reach = float(reach_s.sum()) if reach_s is not None else None
    total_clicks = float(clicks_s.sum()) if clicks_s is not None else None
    total_sessions = float(sessions_s.sum()) if sessions_s is not None else None
    total_users = float(users_s.sum()) if users_s is not None else None

    total_conversions: float | None = None
    if conv_s is not None:
        total_conversions = float(conv_s.sum())
    elif metric_map.get("conversion_status") and metric_map["conversion_status"] in filtered.columns:
        total_conversions = float(_is_truthy_conversion(filtered[metric_map["conversion_status"]]).sum())

    total_leads: float | None = None
    if leads_s is not None:
        total_leads = float(leads_s.sum())
    elif category == "crm_leads" or metric_map.get("lead_id") or metric_map.get("lead_status"):
        total_leads = float(len(filtered))

    total_orders: float | None = None
    if orders_s is not None:
        total_orders = float(orders_s.sum())
    elif category == "ecommerce_sales" and (metric_map.get("customer_id") or metric_map.get("product")):
        total_orders = float(len(filtered))

    kpis: list[dict[str, Any]] = []
    unavailable: list[dict[str, str]] = []

    def add_kpi(key: str, label: str, val: float | None, fmt: str, missing_reason: str | None = None) -> None:
        if val is not None and not np.isnan(val) and not np.isinf(val):
            kpis.append({"key": key, "label": label, "value": round(val, 2), "format": fmt})
        elif missing_reason:
            unavailable.append({"metric": label, "reason": missing_reason})

    add_kpi("total_revenue", "Total Revenue", total_revenue, "currency", "Requires a mapped 'revenue' column.")
    add_kpi("total_spend", "Total Expenditure", total_spend, "currency", "Requires a mapped 'spend' / expenditure column.")
    add_kpi("total_leads", "Total Leads", total_leads, "number", "Requires a 'leads' metric or lead-level records.")
    add_kpi("total_conversions", "Total Conversions", total_conversions, "number", "Requires a 'conversions' or 'conversion_status' column.")

    # Conversion rate
    if total_conversions is not None:
        denom_label, denom_val = None, None
        if total_clicks and total_clicks > 0:
            denom_label, denom_val = "clicks", total_clicks
        elif total_sessions and total_sessions > 0:
            denom_label, denom_val = "sessions", total_sessions
        elif total_leads and total_leads > 0:
            denom_label, denom_val = "leads", total_leads
        if denom_val:
            add_kpi("conversion_rate", f"Conversion Rate (/{denom_label})", (total_conversions / denom_val) * 100.0, "percent")
        else:
            unavailable.append({"metric": "Conversion Rate", "reason": "Requires a non-zero denominator (clicks, sessions, or leads)."})
    else:
        unavailable.append({"metric": "Conversion Rate", "reason": "Requires 'conversions' and a denominator (clicks, sessions, or leads)."})

    # CTR
    if total_clicks is not None and total_impr is not None and total_impr > 0:
        add_kpi("ctr", "Click-Through Rate (CTR)", (total_clicks / total_impr) * 100.0, "percent")
    else:
        unavailable.append({"metric": "CTR", "reason": "Requires both 'clicks' and 'impressions' columns."})

    # CPC
    if total_spend is not None and total_clicks is not None and total_clicks > 0:
        add_kpi("cpc", "Cost Per Click (CPC)", total_spend / total_clicks, "currency")
    else:
        unavailable.append({"metric": "CPC", "reason": "Requires both 'spend' and 'clicks' columns."})

    # CPL
    if total_spend is not None and total_leads is not None and total_leads > 0:
        add_kpi("cpl", "Cost Per Lead (CPL)", total_spend / total_leads, "currency")
    else:
        unavailable.append({"metric": "CPL", "reason": "Requires both 'spend' and 'leads' data."})

    # CAC
    if total_spend is not None and total_conversions is not None and total_conversions > 0:
        add_kpi("cac", "Customer Acquisition Cost (CAC)", total_spend / total_conversions, "currency")
    else:
        unavailable.append({"metric": "CAC", "reason": "Requires both 'spend' and 'conversions' (acquired customers)."})

    # ROI & ROAS
    if total_revenue is not None and total_spend is not None and total_spend > 0:
        add_kpi("roas", "ROAS", total_revenue / total_spend, "multiplier")
        add_kpi("roi", "ROI", ((total_revenue - total_spend) / total_spend) * 100.0, "percent")
    else:
        unavailable.append({"metric": "ROAS / ROI", "reason": "Requires both 'revenue' and 'spend' columns."})

    # AOV
    if total_revenue is not None and total_orders is not None and total_orders > 0:
        add_kpi("aov", "Average Order Value (AOV)", total_revenue / total_orders, "currency")
    elif metric_map.get("aov") and metric_map["aov"] in filtered.columns:
        aov_s = _num_series(filtered, metric_map["aov"])
        if aov_s is not None and not aov_s.dropna().empty:
            add_kpi("aov", "Average Order Value (AOV)", float(aov_s.mean()), "currency")

    # Customer Retention
    cust_col = metric_map.get("customer_id")
    if cust_col and cust_col in filtered.columns:
        counts = filtered[cust_col].dropna().value_counts()
        if len(counts) > 0:
            repeat_pct = float((counts > 1).sum()) / len(counts) * 100.0
            add_kpi("customer_retention", "Repeat Customer Rate", repeat_pct, "percent")

    # Email metrics
    if opens_s is not None and (deliv_s is not None or sent_s is not None):
        denom = float(deliv_s.sum()) if deliv_s is not None and deliv_s.sum() > 0 else float(sent_s.sum()) if sent_s is not None else 0.0
        if denom > 0:
            add_kpi("email_open_rate", "Email Open Rate", (float(opens_s.sum()) / denom) * 100.0, "percent")
            if total_clicks is not None:
                add_kpi("email_ctr", "Email Click-Through Rate", (total_clicks / denom) * 100.0, "percent")

    # Social Engagement Rate
    social_interactions = None
    parts = [s for s in (likes_s, comments_s, shares_s, saves_s) if s is not None]
    if parts:
        social_interactions = sum(float(p.sum()) for p in parts)
    elif eng_s is not None:
        social_interactions = float(eng_s.sum())
    if social_interactions is not None:
        denom = total_reach if (total_reach and total_reach > 0) else (total_impr if (total_impr and total_impr > 0) else None)
        if denom:
            add_kpi("engagement_rate", "Engagement Rate", (social_interactions / denom) * 100.0, "percent")

    # Website sessions / users / rating / NPS
    if total_sessions is not None:
        add_kpi("total_sessions", "Total Sessions", total_sessions, "number")
    if total_users is not None:
        add_kpi("total_users", "Total Users", total_users, "number")
    if metric_map.get("rating") and metric_map["rating"] in filtered.columns:
        r_s = _num_series(filtered, metric_map["rating"])
        if r_s is not None and not r_s.dropna().empty:
            add_kpi("avg_rating", "Average Rating", float(r_s.mean()), "number")
    if metric_map.get("nps") and metric_map["nps"] in filtered.columns:
        n_s = _num_series(filtered, metric_map["nps"])
        if n_s is not None and not n_s.dropna().empty:
            add_kpi("avg_nps", "Average NPS Score", float(n_s.mean()), "number")

    # Trends, Comparisons, Funnel, Correlations, Anomalies
    trends, period_comparison = _compute_trends_and_pop(filtered, metric_map)
    campaign_comparison = _compute_group_comparison(filtered, metric_map, metric_map.get("campaign_name"), "campaign")
    channel_col = metric_map.get("channel") or metric_map.get("product_category") or metric_map.get("industry")
    channel_comparison = _compute_group_comparison(filtered, metric_map, channel_col, "channel")
    funnel = _compute_funnel(
        total_impr=total_impr,
        total_reach=total_reach,
        total_sessions=total_sessions,
        total_sent=float(sent_s.sum()) if sent_s is not None else None,
        total_delivered=float(deliv_s.sum()) if deliv_s is not None else None,
        total_opens=float(opens_s.sum()) if opens_s is not None else None,
        total_clicks=total_clicks,
        total_leads=total_leads,
        total_conversions=total_conversions,
        total_orders=total_orders,
    )
    correlations = _compute_correlations(filtered, columns)
    anomalies = _detect_anomalies(trends, campaign_comparison)
    general_summary = _compute_general_summary(filtered, columns)

    return {
        "row_count": int(len(filtered)),
        "currency": currency,
        "category": category,
        "metric_map": metric_map,
        "kpis": kpis,
        "unavailable_metrics": unavailable,
        "trends": trends,
        "campaign_comparison": campaign_comparison,
        "channel_comparison": channel_comparison,
        "funnel": funnel,
        "correlations": correlations,
        "anomalies": anomalies,
        "period_comparison": period_comparison,
        "general_summary": general_summary,
        "available_filters": available_filters,
    }


def _compute_trends_and_pop(df: pd.DataFrame, metric_map: dict[str, str]) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    date_col = metric_map.get("date")
    if not date_col or date_col not in df.columns:
        return [], None

    work = df.copy()
    work["_parsed_date"] = pd.to_datetime(work[date_col], errors="coerce", format="mixed")
    work = work.dropna(subset=["_parsed_date"]).sort_values("_parsed_date")
    if work.empty:
        return [], None

    numeric_metrics: dict[str, str] = {}
    for m_key in ("revenue", "spend", "conversions", "leads", "clicks", "impressions", "orders", "sessions", "opens", "engagement", "likes", "reach"):
        col_name = metric_map.get(m_key)
        if col_name and col_name in work.columns:
            work[f"_m_{m_key}"] = _to_numeric_clean(work[col_name]).fillna(0.0)
            numeric_metrics[m_key] = f"_m_{m_key}"

    # Fallback: pick up to 3 numeric columns if no standard metrics mapped
    if not numeric_metrics:
        for col in work.columns:
            if col.startswith("_") or col == date_col:
                continue
            num = _to_numeric_clean(work[col])
            if num.notna().mean() > 0.7:
                work[f"_m_{col}"] = num.fillna(0.0)
                numeric_metrics[col] = f"_m_{col}"
                if len(numeric_metrics) >= 3:
                    break

    if not numeric_metrics:
        return [], None

    work["_period"] = work["_parsed_date"].dt.strftime("%Y-%m-%d")
    grouped = work.groupby("_period", as_index=False)[list(numeric_metrics.values())].sum().sort_values("_period")

    trends: list[dict[str, Any]] = []
    for _, row in grouped.iterrows():
        pt: dict[str, Any] = {"date": row["_period"]}
        for m_key, internal_col in numeric_metrics.items():
            pt[m_key] = round(float(row[internal_col]), 2)
        trends.append(pt)

    # Period-over-period comparison (second half vs first half)
    pop: dict[str, Any] | None = None
    if len(trends) >= 4:
        mid = len(trends) // 2
        prev_half = trends[:mid]
        curr_half = trends[mid:]
        deltas: dict[str, Any] = {}
        for m_key in numeric_metrics:
            prev_sum = sum(p.get(m_key, 0.0) for p in prev_half)
            curr_sum = sum(p.get(m_key, 0.0) for p in curr_half)
            pct = ((curr_sum - prev_sum) / prev_sum * 100.0) if prev_sum > 0 else None
            deltas[m_key] = {
                "previous_period": round(prev_sum, 2),
                "current_period": round(curr_sum, 2),
                "change_pct": round(pct, 2) if pct is not None else None,
            }
        pop = {
            "previous_range": f"{prev_half[0]['date']} to {prev_half[-1]['date']}",
            "current_range": f"{curr_half[0]['date']} to {curr_half[-1]['date']}",
            "metrics": deltas,
        }

    return trends, pop


def _compute_group_comparison(
    df: pd.DataFrame, metric_map: dict[str, str], group_col: str | None, group_kind: str
) -> list[dict[str, Any]]:
    if not group_col or group_col not in df.columns:
        return []

    work = df.copy()
    work[group_col] = work[group_col].fillna("Unknown").astype(str)

    agg_cols: dict[str, str] = {}
    for m_key in ("spend", "revenue", "impressions", "clicks", "conversions", "leads", "orders", "sessions", "opens", "likes", "reach"):
        c = metric_map.get(m_key)
        if c and c in work.columns:
            work[f"_g_{m_key}"] = _to_numeric_clean(work[c]).fillna(0.0)
            agg_cols[m_key] = f"_g_{m_key}"

    if not agg_cols:
        # Count records per group
        counts = work[group_col].value_counts().head(20)
        return [{"name": str(k), "records": int(v)} for k, v in counts.items()]

    grouped = work.groupby(group_col, as_index=False)[list(agg_cols.values())].sum()
    grouped["_rows"] = work.groupby(group_col).size().values

    results: list[dict[str, Any]] = []
    for _, row in grouped.iterrows():
        item: dict[str, Any] = {"name": str(row[group_col]), "records": int(row["_rows"])}
        for m_key, internal_col in agg_cols.items():
            item[m_key] = round(float(row[internal_col]), 2)
        if item.get("spend", 0) > 0 and "revenue" in item:
            item["roas"] = round(item["revenue"] / item["spend"], 2)
            item["roi_pct"] = round((item["revenue"] - item["spend"]) / item["spend"] * 100.0, 2)
        if item.get("impressions", 0) > 0 and "clicks" in item:
            item["ctr_pct"] = round(item["clicks"] / item["impressions"] * 100.0, 2)
        if item.get("clicks", 0) > 0 and "spend" in item:
            item["cpc"] = round(item["spend"] / item["clicks"], 2)
        if item.get("conversions", 0) > 0 and "spend" in item:
            item["cpa"] = round(item["spend"] / item["conversions"], 2)
        if item.get("leads", 0) > 0 and "spend" in item:
            item["cpl"] = round(item["spend"] / item["leads"], 2)
        results.append(item)

    sort_key = "revenue" if "revenue" in agg_cols else ("conversions" if "conversions" in agg_cols else ("spend" if "spend" in agg_cols else "records"))
    results.sort(key=lambda x: x.get(sort_key, 0), reverse=True)
    return results[:25]


def _compute_funnel(**vals: float | None) -> list[dict[str, Any]]:
    candidates = [
        ("Impressions", vals.get("total_impr")),
        ("Sessions", vals.get("total_sessions")),
        ("Emails Sent", vals.get("total_sent")),
        ("Delivered", vals.get("total_delivered")),
        ("Opens", vals.get("total_opens")),
        ("Clicks", vals.get("total_clicks")),
        ("Leads", vals.get("total_leads")),
        ("Conversions", vals.get("total_conversions")),
        ("Orders", vals.get("total_orders")),
    ]
    present = [(label, v) for label, v in candidates if v is not None and v > 0]
    if len(present) < 2:
        return []
    top = present[0][1] or 1.0
    funnel = []
    prev_val = None
    for label, v in present:
        stage: dict[str, Any] = {
            "stage": label,
            "value": round(float(v), 2),
            "pct_of_top": round(min(100.0, float(v) / top * 100.0), 2),
        }
        if prev_val and prev_val > 0:
            stage["step_rate_pct"] = round(float(v) / prev_val * 100.0, 2)
        funnel.append(stage)
        prev_val = float(v)
    return funnel


def _compute_correlations(df: pd.DataFrame, columns: list[Any]) -> list[dict[str, Any]]:
    num_cols: list[str] = []
    for col in columns:
        if col.inferred_role == "numeric" and col.column_name in df.columns:
            num_cols.append(col.column_name)
    if len(num_cols) < 2:
        return []

    num_df = pd.DataFrame({c: _to_numeric_clean(df[c]) for c in num_cols[:10]}).dropna()
    if len(num_df) < 5:
        return []
    corr = num_df.corr(numeric_only=True)
    pairs: list[dict[str, Any]] = []
    cols = list(corr.columns)
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            val = corr.iloc[i, j]
            if pd.notna(val):
                pairs.append(
                    {
                        "metric_a": cols[i],
                        "metric_b": cols[j],
                        "correlation": round(float(val), 3),
                        "strength": "Strong" if abs(val) >= 0.7 else ("Moderate" if abs(val) >= 0.4 else "Weak"),
                    }
                )
    pairs.sort(key=lambda x: abs(x["correlation"]), reverse=True)
    return pairs[:12]


def _detect_anomalies(
    trends: list[dict[str, Any]], campaign_comparison: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    anomalies: list[dict[str, Any]] = []
    if len(trends) >= 7:
        for metric in ("spend", "revenue", "conversions", "clicks", "leads"):
            vals = [t.get(metric) for t in trends if isinstance(t.get(metric), (int, float))]
            if len(vals) < 7:
                continue
            arr = np.array(vals, dtype=float)
            mean = float(np.mean(arr))
            std = float(np.std(arr))
            if std <= 0:
                continue
            for t in trends:
                v = t.get(metric)
                if isinstance(v, (int, float)):
                    z = (v - mean) / std
                    if abs(z) >= 2.1:
                        anomalies.append(
                            {
                                "scope": "time_series",
                                "date": t["date"],
                                "metric": metric,
                                "value": round(float(v), 2),
                                "baseline_mean": round(mean, 2),
                                "z_score": round(float(z), 2),
                                "direction": "spike" if z > 0 else "drop",
                                "description": f"{metric.title()} showed an unusual {'spike' if z > 0 else 'drop'} on {t['date']} ({v:.1f} vs avg {mean:.1f}).",
                            }
                        )
    # Also flag high-spend zero-conversion campaigns
    for c in campaign_comparison:
        if c.get("spend", 0) > 0 and c.get("conversions", None) == 0:
            anomalies.append(
                {
                    "scope": "campaign",
                    "campaign": c["name"],
                    "metric": "conversions",
                    "value": 0,
                    "spend": c["spend"],
                    "direction": "efficiency_alert",
                    "description": f"Campaign '{c['name']}' spent {c['spend']:.2f} with 0 recorded conversions.",
                }
            )
    return anomalies[:12]


def _compute_general_summary(df: pd.DataFrame, columns: list[Any]) -> dict[str, Any]:
    numeric_stats: list[dict[str, Any]] = []
    categorical_stats: list[dict[str, Any]] = []
    for col in columns:
        name = col.column_name
        if name not in df.columns:
            continue
        if col.inferred_role == "numeric":
            s = _to_numeric_clean(df[name]).dropna()
            if not s.empty:
                numeric_stats.append(
                    {
                        "column": name,
                        "count": int(len(s)),
                        "sum": round(float(s.sum()), 2),
                        "mean": round(float(s.mean()), 2),
                        "median": round(float(s.median()), 2),
                        "min": round(float(s.min()), 2),
                        "max": round(float(s.max()), 2),
                    }
                )
        elif col.inferred_role == "categorical":
            vc = df[name].dropna().astype(str).value_counts().head(5)
            categorical_stats.append(
                {
                    "column": name,
                    "unique_count": int(df[name].nunique(dropna=True)),
                    "top_values": [{"value": str(k), "count": int(v)} for k, v in vc.items()],
                }
            )
    return {"numeric_columns": numeric_stats[:12], "categorical_columns": categorical_stats[:8]}
