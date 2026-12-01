from __future__ import annotations

import json
import logging
from typing import Any
import httpx
import pandas as pd

from app.analytics.insight_engine import generate_evidence_insights
from app.analytics.kpi_engine import compute_universal_analytics
from app.core.security import is_pii_column, mask_sensitive_summary
from app.forecasting.forecast_engine import inspect_forecast_eligibility, run_forecast

logger = logging.getLogger(__name__)


def build_safe_dataset_context(
    dataset_name: str,
    category: str,
    currency: str,
    df: pd.DataFrame,
    columns: list[Any],
    include_forecast_context: bool = True,
) -> dict[str, Any]:
    """Compute Python-verified dataset summaries without exposing PII records."""
    analytics = compute_universal_analytics(
        df=df,
        columns=columns,
        category=category,
        currency=currency,
    )
    insights = generate_evidence_insights(analytics)

    pii_excluded = [c.column_name for c in columns if is_pii_column(c.column_name)]
    forecast_summary: dict[str, Any] | None = None
    if include_forecast_context:
        elig = inspect_forecast_eligibility(df, columns)
        if elig["eligible"] and elig["target_metrics"]:
            # Pick highest-priority forecast target
            preferred = ["revenue", "conversions", "leads", "orders", "clicks", "sessions"]
            target_col = elig["target_metrics"][0]["column_name"]
            for p in preferred:
                match = next((t["column_name"] for t in elig["target_metrics"] if t.get("mapped_metric") == p), None)
                if match:
                    target_col = match
                    break
            try:
                fc = run_forecast(df, elig["date_columns"][0], target_col, horizon_days=30)
                forecast_summary = {
                    "target_metric": target_col,
                    "best_model": fc["best_model"],
                    "explanation": fc["explanation"],
                }
            except Exception:
                forecast_summary = None

    return {
        "dataset_name": dataset_name,
        "category": category,
        "currency": currency,
        "row_count": analytics["row_count"],
        "kpis": analytics["kpis"],
        "unavailable_metrics": analytics["unavailable_metrics"],
        "top_campaigns": analytics["campaign_comparison"][:8],
        "bottom_campaigns": list(reversed(analytics["campaign_comparison"][-3:])) if len(analytics["campaign_comparison"]) > 3 else [],
        "channels": analytics["channel_comparison"][:8],
        "period_comparison": analytics["period_comparison"],
        "anomalies": analytics["anomalies"][:6],
        "correlations": analytics["correlations"][:5],
        "insights": insights,
        "general_summary": analytics["general_summary"],
        "forecast_summary": forecast_summary,
        "pii_columns_excluded": pii_excluded,
    }


def answer_marketing_question(
    question: str,
    context: dict[str, Any],
    ai_config: dict[str, Any],
) -> dict[str, Any]:
    """Answer user's natural-language question using Python-computed metrics + optional LLM."""
    provider = (ai_config.get("ai_provider") or "none").lower()
    api_key = (ai_config.get("_api_key") or "").strip()

    # Always compute deterministic analytical response first so evidence & numbers are grounded
    local_resp = _deterministic_analytical_answer(question, context)

    if provider == "none" or not api_key:
        return local_resp

    safe_context_str = mask_sensitive_summary(json.dumps(context, default=str))
    system_prompt = (
        "You are MarketingFlow AI's Senior Marketing Data Analyst. "
        "Answer the user's question STRICTLY using the verified dataset summary JSON provided. "
        "NEVER invent numbers, campaigns, or facts not present in the JSON. "
        "Distinguish clearly between observed facts and recommended actions, and state data limitations. "
        "Respond as JSON with keys: answer (string), evidence (list of strings), limitations (list of strings), recommendations (list of strings)."
    )
    user_prompt = f"Verified Dataset Context:\n{safe_context_str}\n\nQuestion: {question}"

    try:
        llm_parsed = _call_configured_provider(provider, api_key, ai_config, system_prompt, user_prompt)
        if llm_parsed and isinstance(llm_parsed.get("answer"), str):
            return {
                "answer": llm_parsed["answer"],
                "evidence": llm_parsed.get("evidence") or local_resp["evidence"],
                "limitations": llm_parsed.get("limitations") or local_resp["limitations"],
                "recommendations": llm_parsed.get("recommendations") or local_resp["recommendations"],
                "provider_used": provider,
            }
    except Exception as exc:
        logger.warning("External AI provider '%s' failed (%s); falling back to analytical engine.", provider, type(exc).__name__)
        local_resp["limitations"].append(
            f"Configured AI provider ({provider}) could not be reached ({type(exc).__name__}); answered using local Python analytical engine."
        )
    return local_resp


def _call_configured_provider(
    provider: str,
    api_key: str,
    ai_config: dict[str, Any],
    system_prompt: str,
    user_prompt: str,
) -> dict[str, Any] | None:
    model = ai_config.get("ai_model") or ""
    base_url = (ai_config.get("ai_base_url") or "").rstrip("/")

    if provider in ("openai", "openai_compatible"):
        url = (base_url or "https://api.openai.com/v1") + "/chat/completions"
        mdl = model or "gpt-4o-mini"
        with httpx.Client(timeout=25.0) as client:
            resp = client.post(
                url,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": mdl,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.2,
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            return json.loads(content)

    if provider == "gemini":
        from google import genai
        client = genai.Client(api_key=api_key)
        mdl = model or "gemini-2.5-flash"
        res = client.models.generate_content(
            model=mdl,
            contents=f"{system_prompt}\n\n{user_prompt}",
        )
        text = (res.text or "").strip().strip("`")
        if text.startswith("json"):
            text = text[4:].strip()
        return json.loads(text)

    if provider == "anthropic":
        mdl = model or "claude-3-5-haiku-latest"
        with httpx.Client(timeout=25.0) as client:
            resp = client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": mdl,
                    "max_tokens": 1000,
                    "system": system_prompt,
                    "messages": [{"role": "user", "content": user_prompt}],
                },
            )
            resp.raise_for_status()
            text = resp.json()["content"][0]["text"].strip().strip("`")
            if text.startswith("json"):
                text = text[4:].strip()
            return json.loads(text)

    return None


def _deterministic_analytical_answer(question: str, ctx: dict[str, Any]) -> dict[str, Any]:
    q = question.lower()
    currency = ctx.get("currency", "INR")
    kpis = {k["key"]: k for k in ctx.get("kpis", [])}
    campaigns = ctx.get("top_campaigns", [])
    channels = ctx.get("channels", [])
    anomalies = ctx.get("anomalies", [])
    pop = ctx.get("period_comparison")
    fc = ctx.get("forecast_summary")

    evidence: list[str] = []
    limitations: list[str] = [
        "Generated by MarketingFlow AI's local Python analytical engine (zero external LLM calls required).",
    ]
    if ctx.get("pii_columns_excluded"):
        limitations.append(
            f"PII columns ({', '.join(ctx['pii_columns_excluded'])}) are excluded from external AI prompts for privacy."
        )
    recommendations: list[str] = []
    answer_parts: list[str] = []

    if any(w in q for w in ("forecast", "predict", "next 30", "future")):
        if fc:
            answer_parts.append(fc["explanation"])
            evidence.append(f"Best backtested model: {fc['best_model']} on target '{fc['target_metric']}'.")
            recommendations.append("Open Forecasting Center to inspect prediction intervals and compare alternative models.")
        else:
            answer_parts.append("Time-series forecasting could not be run automatically on this dataset (missing date column or insufficient historical periods).")
            limitations.append("At least 7 dated historical periods and a numeric target metric are needed for forecasting.")

    elif any(w in q for w in ("best", "highest roi", "top", "perform")):
        if campaigns:
            ranked = sorted(campaigns, key=lambda c: c.get("roas", c.get("conversions", c.get("revenue", 0))), reverse=True)
            best = ranked[0]
            answer_parts.append(
                f"Based on '{ctx['dataset_name']}', the top-performing campaign is **{best['name']}**."
            )
            details = [f"{k}: {v}" for k, v in best.items() if k != "name"]
            evidence.append(f"Campaign '{best['name']}' metrics -> {', '.join(details[:6])}.")
            recommendations.append(f"Scale or replicate targeting and creative structure from '{best['name']}' while tracking marginal CPA.")
        elif channels:
            best = channels[0]
            answer_parts.append(f"The top channel/category is **{best['name']}** across {best.get('records', 0)} record(s).")
            evidence.append(f"Channel '{best['name']}': {best}.")
            recommendations.append(f"Prioritize budget and content cadence on '{best['name']}' while benchmarking secondary channels.")
        else:
            answer_parts.append(f"Analyzed {ctx['row_count']} rows in '{ctx['dataset_name']}', though no campaign or channel column is mapped.")

    elif any(w in q for w in ("wast", "worst", "problem", "drop", "decreas", "unusual", "anomal")):
        wasteful = [c for c in campaigns if c.get("spend", 0) > 0 and c.get("roas", 99) < 1.2]
        if wasteful:
            worst = sorted(wasteful, key=lambda c: c.get("roas", 0))[0]
            answer_parts.append(
                f"Campaign **{worst['name']}** shows the weakest efficiency with {worst.get('spend', 0):,.2f} {currency} spend and {worst.get('roas', 0):.2f}x ROAS."
            )
            evidence.append(f"Underperformer metrics: spend={worst.get('spend')}, conversions={worst.get('conversions', 'N/A')}, revenue={worst.get('revenue', 'N/A')}.")
            recommendations.append(f"Pause or tighten targeting on '{worst['name']}' and audit landing-page conversion tracking.")
        if anomalies:
            answer_parts.append(f"Detected {len(anomalies)} statistical anomaly/efficiency alert(s), including: {anomalies[0]['description']}")
            for a in anomalies[:3]:
                evidence.append(a["description"])
        if not answer_parts:
            answer_parts.append("No major statistical anomalies or zero-conversion high-spend campaigns were flagged in the current dataset.")

    elif any(w in q for w in ("cost per lead", "cpl", "cac", "conversion", "roi", "roas", "revenue", "spend")):
        if kpis:
            summary_bits = [f"{v['label']}: {v['value']:,.2f} ({v['format']})" for v in list(kpis.values())[:6]]
            answer_parts.append(f"Here are the verified KPIs for **{ctx['dataset_name']}**: " + "; ".join(summary_bits) + ".")
            evidence.extend(summary_bits)
        else:
            answer_parts.append("Standard marketing KPIs could not be calculated because spend/revenue/conversion columns are not mapped.")
        if ctx.get("unavailable_metrics"):
            for um in ctx["unavailable_metrics"][:3]:
                limitations.append(f"{um['metric']} unavailable: {um['reason']}")

    elif any(w in q for w in ("compare", "month", "period", "trend")):
        if pop and pop.get("metrics"):
            changes = []
            for m, vals in pop["metrics"].items():
                if vals.get("change_pct") is not None:
                    changes.append(f"{m}: {vals['change_pct']:+.1f}% ({vals['previous_period']:,.1f} -> {vals['current_period']:,.1f})")
            answer_parts.append(
                f"Comparing **{pop['current_range']}** against **{pop['previous_range']}**: " + "; ".join(changes) + "."
            )
            evidence.extend(changes)
        else:
            answer_parts.append("Period-over-period comparison requires at least 4 dated periods in the dataset.")

    if not answer_parts:
        # Comprehensive executive summary fallback
        kpi_text = ", ".join(f"{v['label']} = {v['value']:,.2f}" for v in list(kpis.values())[:5])
        answer_parts.append(
            f"Summary for **{ctx['dataset_name']}** ({ctx['row_count']} rows, category `{ctx['category']}`): "
            + (kpi_text if kpi_text else "general numeric/categorical profile computed.")
        )
        for ins in ctx.get("insights", [])[:3]:
            evidence.append(f"{ins['title']} — {ins['evidence']}")
            recommendations.append(ins["recommendation"])

    if not recommendations:
        for ins in ctx.get("insights", [])[:2]:
            recommendations.append(ins["recommendation"])
    if not evidence and kpis:
        evidence = [f"{v['label']}: {v['value']:,.2f}" for v in list(kpis.values())[:4]]

    return {
        "answer": "\n\n".join(answer_parts),
        "evidence": evidence,
        "limitations": limitations,
        "recommendations": recommendations,
        "provider_used": "local_analytical_engine",
    }
