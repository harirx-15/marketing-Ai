from __future__ import annotations

import io
import json
from datetime import datetime, timezone
from typing import Any
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.analytics.insight_engine import generate_evidence_insights
from app.analytics.kpi_engine import compute_universal_analytics
from app.models.models import (
    CustomerSegment,
    DataQualityReport,
    Dataset,
    DatasetColumn,
    ForecastRun,
    LeadRecord,
    Workspace,
)
from app.services.file_parser import load_dataset_dataframe


def build_report_content(
    db: Session,
    workspace: Workspace,
    dataset: Dataset | None,
    report_type: str,
    reporting_period: str,
) -> dict[str, Any]:
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    if not dataset:
        return {
            "workspace_name": workspace.name,
            "dataset_name": "No dataset selected",
            "analysis_date": now_str,
            "reporting_period": reporting_period,
            "report_type": report_type,
            "executive_summary": f"Workspace '{workspace.name}' currently has no selected dataset for analytical reporting.",
            "dataset_overview": {},
            "kpis": [],
            "campaigns": [],
            "channels": [],
            "trends": [],
            "customer_insights": [],
            "forecast_results": None,
            "problems": [],
            "recommendations": ["Upload and confirm a marketing dataset in Universal Data Lab to populate analytical sections."],
            "methodology": "No dataset analyzed.",
        }

    cols = db.query(DatasetColumn).filter(DatasetColumn.dataset_id == dataset.id).all()
    df = load_dataset_dataframe(dataset.stored_path, dataset.cleaned_path, dataset.file_format, use_cleaned=True)
    analytics = compute_universal_analytics(df, cols, dataset.confirmed_category, workspace.currency)
    insights = generate_evidence_insights(analytics)

    qr = (
        db.query(DataQualityReport)
        .filter(DataQualityReport.dataset_id == dataset.id)
        .order_by(DataQualityReport.created_at.desc())
        .first()
    )
    latest_fc = (
        db.query(ForecastRun)
        .filter(ForecastRun.dataset_id == dataset.id)
        .order_by(ForecastRun.created_at.desc())
        .first()
    )
    segments = (
        db.query(CustomerSegment)
        .filter(CustomerSegment.dataset_id == dataset.id)
        .all()
    )
    lead_count = db.query(LeadRecord).filter(LeadRecord.dataset_id == dataset.id).count()

    problems = [a["description"] for a in analytics["anomalies"][:5]]
    if qr:
        problems.extend(json.loads(qr.warnings_json or "[]")[:3])

    recommendations = [ins["recommendation"] for ins in insights]
    if latest_fc:
        recommendations.extend(json.loads(latest_fc.recommendations_json or "[]")[:2])

    kpi_highlights = ", ".join(f"{k['label']}: {k['value']:,.2f}" for k in analytics["kpis"][:4])
    exec_summary = (
        f"MarketingFlow AI analyzed '{dataset.name}' ({dataset.row_count} rows, {dataset.column_count} columns, "
        f"category: {dataset.confirmed_category}) for workspace '{workspace.name}'. "
        + (f"Key metrics: {kpi_highlights}." if kpi_highlights else "General statistical profiling completed.")
    )

    return {
        "workspace_name": workspace.name,
        "currency": workspace.currency,
        "dataset_name": dataset.name,
        "analysis_date": now_str,
        "reporting_period": reporting_period,
        "report_type": report_type,
        "executive_summary": exec_summary,
        "dataset_overview": {
            "rows": dataset.row_count,
            "columns": dataset.column_count,
            "category": dataset.confirmed_category,
            "completeness_pct": qr.completeness_pct if qr else 100.0,
            "is_demo": dataset.is_demo,
        },
        "kpis": analytics["kpis"],
        "campaigns": analytics["campaign_comparison"][:10],
        "channels": analytics["channel_comparison"][:10],
        "trends": analytics["trends"][-15:],
        "customer_insights": [
            {
                "segment_name": s.segment_name,
                "segment_size": s.segment_size,
                "pct_of_total": s.pct_of_total,
                "interpretation": s.interpretation,
            }
            for s in segments
        ],
        "lead_records_analyzed": lead_count,
        "forecast_results": (
            {
                "target_metric": latest_fc.target_metric,
                "best_model": latest_fc.best_model,
                "horizon_days": latest_fc.horizon_days,
                "explanation": latest_fc.explanation,
            }
            if latest_fc
            else None
        ),
        "problems": problems,
        "recommendations": list(dict.fromkeys(recommendations)),
        "methodology": (
            "KPIs are computed strictly from mapped dataset columns using Pandas/NumPy. "
            "Forecasts (when present) use chronological train/test splits across statistical baselines and exponential smoothing."
        ),
    }


def export_report_pdf_bytes(title: str, content: dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, title=title)
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph(f"<b>{title}</b>", styles["Title"]))
    story.append(
        Paragraph(
            f"Workspace: {content.get('workspace_name')} | Dataset: {content.get('dataset_name')} | "
            f"Date: {content.get('analysis_date')} | Period: {content.get('reporting_period')}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 12))

    story.append(Paragraph("<b>1. Executive Summary</b>", styles["Heading2"]))
    story.append(Paragraph(content.get("executive_summary", ""), styles["Normal"]))
    story.append(Spacer(1, 10))

    if content.get("kpis"):
        story.append(Paragraph("<b>2. Key Performance Indicators</b>", styles["Heading2"]))
        table_data = [["Metric", "Value", "Format"]] + [
            [k["label"], f"{k['value']:,.2f}", k["format"]] for k in content["kpis"]
        ]
        tbl = Table(table_data, colWidths=[230, 120, 100])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                ]
            )
        )
        story.append(tbl)
        story.append(Spacer(1, 10))

    if content.get("campaigns"):
        story.append(Paragraph("<b>3. Top Campaigns</b>", styles["Heading2"]))
        camp_rows = [["Campaign", "Spend", "Revenue", "Conversions", "ROAS"]]
        for c in content["campaigns"][:8]:
            camp_rows.append(
                [
                    str(c.get("name", ""))[:32],
                    str(c.get("spend", "-")),
                    str(c.get("revenue", "-")),
                    str(c.get("conversions", "-")),
                    str(c.get("roas", "-")),
                ]
            )
        tbl2 = Table(camp_rows, colWidths=[180, 75, 75, 75, 65])
        tbl2.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(tbl2)
        story.append(Spacer(1, 10))

    if content.get("forecast_results"):
        fc = content["forecast_results"]
        story.append(Paragraph("<b>4. Forecasting Summary</b>", styles["Heading2"]))
        story.append(Paragraph(f"Target: {fc['target_metric']} | Model: {fc['best_model']} | {fc['explanation']}", styles["Normal"]))
        story.append(Spacer(1, 10))

    if content.get("problems"):
        story.append(Paragraph("<b>5. Identified Issues &amp; Warnings</b>", styles["Heading2"]))
        for p in content["problems"]:
            story.append(Paragraph(f"• {p}", styles["Normal"]))
        story.append(Spacer(1, 8))

    if content.get("recommendations"):
        story.append(Paragraph("<b>6. Recommendations</b>", styles["Heading2"]))
        for r in content["recommendations"]:
            story.append(Paragraph(f"• {r}", styles["Normal"]))
        story.append(Spacer(1, 8))

    story.append(Paragraph("<b>7. Methodology &amp; Limitations</b>", styles["Heading2"]))
    story.append(Paragraph(content.get("methodology", ""), styles["Normal"]))

    doc.build(story)
    return buf.getvalue()


def export_report_excel_bytes(title: str, content: dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        summary_df = pd.DataFrame(
            [
                {"Field": "Title", "Value": title},
                {"Field": "Workspace", "Value": content.get("workspace_name")},
                {"Field": "Dataset", "Value": content.get("dataset_name")},
                {"Field": "Analysis Date", "Value": content.get("analysis_date")},
                {"Field": "Reporting Period", "Value": content.get("reporting_period")},
                {"Field": "Executive Summary", "Value": content.get("executive_summary")},
            ]
        )
        summary_df.to_excel(writer, sheet_name="Executive Summary", index=False)

        if content.get("kpis"):
            pd.DataFrame(content["kpis"]).to_excel(writer, sheet_name="KPIs", index=False)
        if content.get("campaigns"):
            pd.DataFrame(content["campaigns"]).to_excel(writer, sheet_name="Campaigns", index=False)
        if content.get("channels"):
            pd.DataFrame(content["channels"]).to_excel(writer, sheet_name="Channels", index=False)
        if content.get("trends"):
            pd.DataFrame(content["trends"]).to_excel(writer, sheet_name="Trends", index=False)
        if content.get("customer_insights"):
            pd.DataFrame(content["customer_insights"]).to_excel(writer, sheet_name="Segments", index=False)
        if content.get("recommendations"):
            pd.DataFrame({"Recommendation": content["recommendations"]}).to_excel(
                writer, sheet_name="Recommendations", index=False
            )
    return buf.getvalue()
