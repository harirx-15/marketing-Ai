from __future__ import annotations

import io
import json
import pandas as pd
from fastapi.testclient import TestClient


def test_health_and_workspace_isolation(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    ws1 = client.post("/api/workspaces", json={"name": "Client Alpha", "industry": "SaaS", "currency": "USD"}).json()
    ws2 = client.post("/api/workspaces", json={"name": "Client Beta", "industry": "Retail", "currency": "INR"}).json()
    assert ws1["id"] != ws2["id"]

    # Upload CSV into ws1 only
    csv_data = (
        "date,campaign_name,channel,impressions,clicks,advertising_cost,conversions,revenue\n"
        "2026-01-01,Brand Search,Google Ads,10000,300,1500,15,6000\n"
        "2026-01-02,Brand Search,Google Ads,11000,330,1600,18,7200\n"
    )
    up = client.post(
        "/api/datasets/upload",
        data={"workspace_id": str(ws1["id"]), "name": "Alpha Ads"},
        files={"file": ("alpha.csv", csv_data.encode("utf-8"), "text/csv")},
    )
    assert up.status_code == 201
    ds_id = up.json()["id"]

    # Verify ws2 cannot see ws1's dataset
    ws1_list = client.get(f"/api/datasets?workspace_id={ws1['id']}").json()
    ws2_list = client.get(f"/api/datasets?workspace_id={ws2['id']}").json()
    assert any(d["id"] == ds_id for d in ws1_list)
    assert len(ws2_list) == 0

    # Rename and delete ws2 cleanly
    upd = client.patch(f"/api/workspaces/{ws2['id']}", json={"name": "Client Beta Renamed"})
    assert upd.status_code == 200
    assert upd.json()["name"] == "Client Beta Renamed"
    assert client.delete(f"/api/workspaces/{ws2['id']}").status_code == 200


def test_file_parsers_classification_quality_cleaning_and_deletion(client: TestClient):
    ws = client.post("/api/workspaces", json={"name": "Parser Test Client"}).json()

    # 1. Invalid extension rejected
    bad = client.post(
        "/api/datasets/upload",
        data={"workspace_id": str(ws["id"])},
        files={"file": ("script.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad.status_code == 400

    # 2. XLSX upload with duplicates, missing value, and whitespace
    df = pd.DataFrame(
        [
            {"date": "2026-02-01", "campaign_name": "Spring", "impressions": 5000, "clicks": 150, "total_spend": 1000, "conversions": 10, "revenue": 4000},
            {"date": "2026-02-01", "campaign_name": "Spring", "impressions": 5000, "clicks": 150, "total_spend": 1000, "conversions": 10, "revenue": 4000},
            {"date": "2026-02-02", "campaign_name": " Spring ", "impressions": 6000, "clicks": None, "total_spend": 1200, "conversions": 12, "revenue": 4800},
        ]
    )
    xlsx_buf = io.BytesIO()
    df.to_excel(xlsx_buf, index=False)
    xlsx_buf.seek(0)

    up_xlsx = client.post(
        "/api/datasets/upload",
        data={"workspace_id": str(ws["id"]), "name": "XLSX Ads"},
        files={"file": ("ads.xlsx", xlsx_buf.read(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert up_xlsx.status_code == 201
    detail = up_xlsx.json()
    assert detail["detected_category"] == "digital_advertising"
    assert detail["quality_report"]["duplicate_rows"] == 1
    assert detail["quality_report"]["missing_cells"] >= 1

    # Column mapping override & confirmation
    ds_id = detail["id"]
    map_res = client.put(
        f"/api/datasets/{ds_id}/mapping",
        json={"confirmed_category": "digital_advertising", "mappings": {"total_spend": "spend"}, "confirm_dataset": True},
    )
    assert map_res.status_code == 200
    assert map_res.json()["is_confirmed"] is True

    # Safe cleaning (removes duplicate & fills missing clicks)
    clean_res = client.post(
        f"/api/datasets/{ds_id}/clean",
        json={"remove_duplicates": True, "trim_whitespace": True, "numeric_fill_strategy": "median", "approve_save": True},
    )
    assert clean_res.status_code == 200
    assert clean_res.json()["has_cleaned_version"] is True
    assert clean_res.json()["row_count"] == 2
    assert len(clean_res.json()["cleaning_operations"]) >= 2

    # JSON unfamiliar dataset -> general_marketing
    json_bytes = json.dumps([{"custom_score": 42, "region": "North"}, {"custom_score": 58, "region": "South"}]).encode("utf-8")
    up_json = client.post(
        "/api/datasets/upload",
        data={"workspace_id": str(ws["id"]), "name": "Custom Survey"},
        files={"file": ("custom.json", json_bytes, "application/json")},
    )
    assert up_json.status_code == 201
    assert up_json.json()["detected_category"] == "general_marketing"

    # Analytics on unfamiliar dataset does NOT fabricate ROAS/CTR
    gen_analytics = client.post(f"/api/analytics/{up_json.json()['id']}", json={}).json()
    kpi_keys = {k["key"] for k in gen_analytics["kpis"]}
    assert "roas" not in kpi_keys
    assert "ctr" not in kpi_keys
    assert len(gen_analytics["unavailable_metrics"]) > 0

    # Delete dataset & verify gone
    assert client.delete(f"/api/datasets/{ds_id}").status_code == 200
    assert client.get(f"/api/datasets/{ds_id}").status_code == 404


def test_demo_bootstrap_analytics_forecast_ai_segmentation_leads_automation_reports(client: TestClient):
    # Bootstrap full demo workspace (7 realistic synthetic datasets + workflows)
    boot = client.post("/api/demo/bootstrap")
    assert boot.status_code == 200
    ws_id = boot.json()["workspace_id"]
    datasets = client.get(f"/api/datasets?workspace_id={ws_id}").json()
    assert len(datasets) >= 7

    ads_ds = next(d for d in datasets if d["detected_category"] == "digital_advertising")
    crm_ds = next(d for d in datasets if "CRM & Lead Pipeline" in d["name"])
    ecom_ds = next(d for d in datasets if d["detected_category"] == "ecommerce_sales")

    # Analytics on Digital Ads
    an = client.post(f"/api/analytics/{ads_ds['id']}", json={}).json()
    kpi_keys = {k["key"] for k in an["kpis"]}
    assert {"total_revenue", "total_spend", "roas", "ctr", "cpc", "conversion_rate"}.issubset(kpi_keys)
    assert len(an["campaign_comparison"]) == 4
    assert len(an["trends"]) >= 50

    # Forecasting on Digital Ads revenue
    elig = client.get(f"/api/forecasting/{ads_ds['id']}/eligibility").json()
    assert elig["eligible"] is True
    fc = client.post(
        "/api/forecasting/run",
        json={"dataset_id": ads_ds["id"], "target_metric": "revenue", "horizon_days": 30},
    )
    assert fc.status_code == 200
    fc_data = fc.json()
    assert fc_data["best_model"]
    assert len(fc_data["model_comparisons"]) >= 4
    assert any(p["predicted"] is not None for p in fc_data["forecast_points"])

    # Forecasting safeguard on CRM dataset without primary date series or non-time-series
    # AI Analyst (works locally with no API key)
    ai_res = client.post(
        "/api/ai/ask",
        json={"dataset_id": ads_ds["id"], "question": "Which marketing campaign performed best and which is wasting money?"},
    )
    assert ai_res.status_code == 200
    assert ai_res.json()["provider_used"] == "local_analytical_engine"
    assert len(ai_res.json()["evidence"]) > 0

    # Segmentation (RFM on E-commerce)
    seg_res = client.post("/api/segmentation/run", json={"dataset_id": ecom_ds["id"], "method": "rfm"})
    assert seg_res.status_code == 200
    assert seg_res.json()["method"] == "rfm"
    assert len(seg_res.json()["segments"]) >= 2
    exp_csv = client.get(f"/api/segmentation/{ecom_ds['id']}/export?method=rfm")
    assert exp_csv.status_code == 200
    assert "segment" in exp_csv.text

    # Lead Intelligence on CRM vs non-CRM safeguard
    lead_non = client.post("/api/leads/analyze", json={"dataset_id": ads_ds["id"]}).json()
    assert lead_non["applicable"] is False

    lead_res = client.post("/api/leads/analyze", json={"dataset_id": crm_ds["id"]}).json()
    assert lead_res["applicable"] is True
    assert lead_res["summary"]["total_leads"] == 80
    assert lead_res["summary"]["rescue_candidates"] > 0
    first_lead_id = lead_res["leads"][0]["id"]
    draft = client.post("/api/leads/draft-message", json={"lead_id": first_lead_id, "channel": "email"}).json()
    assert "approval" in draft["approval_notice"].lower()

    # Campaign Intelligence
    camp = client.get(f"/api/campaigns/{ads_ds['id']}").json()
    assert camp["applicable"] is True
    assert len(camp["underperformers"]) >= 1

    # Automation Studio: dry-run & execute seeded workflow
    wfs = client.get(f"/api/automation/workflows?workspace_id={ws_id}").json()
    assert len(wfs) >= 2
    lead_wf = next(w for w in wfs if w["trigger_type"] == "lead_score_threshold")
    dry = client.post(f"/api/automation/workflows/{lead_wf['id']}/run", json={"dataset_id": crm_ds["id"], "dry_run": True}).json()
    assert dry["status"] == "dry_run"

    real_run = client.post(f"/api/automation/workflows/{lead_wf['id']}/run", json={"dataset_id": crm_ds["id"], "dry_run": False}).json()
    assert real_run["status"] in ("pending_approval", "completed")
    execs = client.get(f"/api/automation/executions?workspace_id={ws_id}").json()
    assert len(execs) >= 2

    tasks = client.get(f"/api/automation/tasks?workspace_id={ws_id}").json()
    if tasks:
        t_upd = client.patch(f"/api/automation/tasks/{tasks[0]['id']}", json={"status": "approved"})
        assert t_upd.status_code == 200
        assert t_upd.json()["status"] == "approved"

    # Scenario Simulator
    sim = client.post(
        "/api/simulator/calculate",
        json={
            "workspace_id": ws_id,
            "name": "Q4 Scale Test",
            "save": True,
            "base_inputs": {"monthly_spend": 100000, "cost_per_lead": 200, "conversion_rate_pct": 5, "average_order_value": 10000, "follow_up_capacity": 600},
            "adjusted_inputs": {"monthly_spend": 150000, "cost_per_lead": 200, "conversion_rate_pct": 6, "average_order_value": 10000, "follow_up_capacity": 800},
        },
    ).json()
    assert sim["base_outputs"]["estimated_conversions"] == 25.0
    assert sim["adjusted_outputs"]["estimated_conversions"] == 45.0
    assert sim["saved_id"] is not None

    # Reports: generate + PDF export + Excel export
    rep = client.post(
        "/api/reports",
        json={"workspace_id": ws_id, "dataset_id": ads_ds["id"], "title": "Executive Performance Report"},
    )
    assert rep.status_code == 201
    rep_id = rep.json()["id"]

    pdf_res = client.get(f"/api/reports/{rep_id}/export/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.content[:4] == b"%PDF"

    xlsx_res = client.get(f"/api/reports/{rep_id}/export/excel")
    assert xlsx_res.status_code == 200
    assert len(xlsx_res.content) > 500
