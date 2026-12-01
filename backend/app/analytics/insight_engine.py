from __future__ import annotations

from typing import Any


def generate_evidence_insights(analytics: dict[str, Any]) -> list[dict[str, Any]]:
    """Derive plain-English, evidence-backed marketing insights and recommendations."""
    insights: list[dict[str, Any]] = []
    kpis = {k["key"]: k["value"] for k in analytics.get("kpis", [])}
    campaigns = analytics.get("campaign_comparison", [])
    channels = analytics.get("channel_comparison", [])
    pop = analytics.get("period_comparison")
    anomalies = analytics.get("anomalies", [])
    currency = analytics.get("currency", "INR")

    # 1. Overall ROAS / ROI health
    if "roas" in kpis:
        roas = kpis["roas"]
        if roas >= 3.0:
            insights.append(
                {
                    "type": "positive",
                    "title": f"Strong overall return on ad spend ({roas:.2f}x ROAS)",
                    "evidence": f"Total revenue ({kpis.get('total_revenue'):,.2f} {currency}) compared to total expenditure ({kpis.get('total_spend'):,.2f} {currency}).",
                    "recommendation": "Identify top-ROAS campaigns and test controlled 15-20% budget expansion while monitoring marginal CPA.",
                }
            )
        elif roas < 1.5:
            insights.append(
                {
                    "type": "warning",
                    "title": f"Low overall ROAS ({roas:.2f}x) indicates margin pressure",
                    "evidence": f"Revenue ({kpis.get('total_revenue'):,.2f} {currency}) is close to or below spend ({kpis.get('total_spend'):,.2f} {currency}).",
                    "recommendation": "Audit high-spend, low-conversion campaigns immediately and pause or tighten audience targeting.",
                }
            )

    # 2. Top & bottom campaign identification
    if len(campaigns) >= 2:
        by_roas = [c for c in campaigns if "roas" in c and c.get("spend", 0) > 0]
        if by_roas:
            best = max(by_roas, key=lambda x: x["roas"])
            worst = min(by_roas, key=lambda x: x["roas"])
            insights.append(
                {
                    "type": "info",
                    "title": f"Top campaign by efficiency: {best['name']} ({best['roas']:.2f}x ROAS)",
                    "evidence": f"Generated {best.get('revenue', 0):,.2f} {currency} revenue on {best.get('spend', 0):,.2f} {currency} spend.",
                    "recommendation": "Use winning creatives and audience signals from this campaign as benchmarks for underperformers.",
                }
            )
            if worst["name"] != best["name"] and worst["roas"] < 1.2:
                insights.append(
                    {
                        "type": "warning",
                        "title": f"Underperforming campaign detected: {worst['name']} ({worst['roas']:.2f}x ROAS)",
                        "evidence": f"Spent {worst.get('spend', 0):,.2f} {currency} with only {worst.get('revenue', 0):,.2f} {currency} in attributed revenue.",
                        "recommendation": "Review landing-page conversion rates, ad relevance, and keyword/audience exclusions before allocating additional budget.",
                    }
                )

    # 3. Channel spread
    if len(channels) >= 2:
        top_ch = channels[0]
        insights.append(
            {
                "type": "info",
                "title": f"Leading channel/category: {top_ch['name']}",
                "evidence": f"Accounts for {top_ch.get('revenue', top_ch.get('conversions', top_ch.get('records', 0))):,.2f} in primary volume across {top_ch.get('records', 0)} record(s).",
                "recommendation": "Compare marginal CPA across secondary channels before shifting mix.",
            }
        )

    # 4. Period-over-period shift
    if pop and pop.get("metrics"):
        for metric in ("conversions", "revenue", "leads", "spend"):
            m = pop["metrics"].get(metric)
            if m and m.get("change_pct") is not None and abs(m["change_pct"]) >= 12:
                direction = "increased" if m["change_pct"] > 0 else "decreased"
                insights.append(
                    {
                        "type": "positive" if (m["change_pct"] > 0 and metric != "spend") else "warning",
                        "title": f"{metric.title()} {direction} by {abs(m['change_pct']):.1f}% period-over-period",
                        "evidence": f"Changed from {m['previous_period']:,.2f} ({pop['previous_range']}) to {m['current_period']:,.2f} ({pop['current_range']}).",
                        "recommendation": "Cross-check channel mix, seasonality, and tracking consistency during the inflection window.",
                    }
                )
                break

    # 5. Anomalies
    for anom in anomalies[:2]:
        insights.append(
            {
                "type": "warning",
                "title": "Unusual performance shift detected",
                "evidence": anom["description"],
                "recommendation": "Investigate campaign edits, tracking pixel health, or external demand shocks on this date/campaign.",
            }
        )

    if not insights:
        insights.append(
            {
                "type": "info",
                "title": "General dataset summary generated",
                "evidence": f"Analyzed {analytics.get('row_count', 0)} record(s) across {len(analytics.get('general_summary', {}).get('numeric_columns', []))} numeric field(s).",
                "recommendation": "Map additional marketing columns (such as spend, revenue, or conversions) in Universal Data Lab to unlock specialized ROI and funnel metrics.",
            }
        )

    return insights
