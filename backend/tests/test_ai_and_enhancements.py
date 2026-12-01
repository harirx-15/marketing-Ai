from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.ai.error_handler import classify_ai_error
from app.ai.key_manager import get_effective_api_key


def test_encrypted_key_management_and_error_classification(client: TestClient):
    # 1. Verify initial settings expose NO plaintext secret
    st = client.get("/api/settings/ai").json()
    assert st["api_key_configured"] is False
    assert st["masked_key"] == ""

    # 2. Save Google AI Studio key via API -> stored encrypted, never returned in full
    upd = client.put(
        "/api/settings/ai",
        json={
            "ai_provider": "google_ai_studio",
            "ai_model": "gemini-2.5-flash",
            "ai_api_key": "AIzaSyTestSecretKey1234567890",
            "ai_allow_pii": False,
        },
    )
    assert upd.status_code == 200
    body = upd.json()
    assert body["api_key_configured"] is True
    assert body["storage_mode"] == "encrypted_local_store"
    assert "AIzaSyTestSecretKey1234567890" not in str(body)
    assert body["masked_key"].startswith("AIza") and body["masked_key"].endswith("7890")

    # Verify raw encrypted file on disk does NOT contain plaintext key
    enc_bytes = (get_settings().storage_dir / ".mf_ai_secrets.enc").read_bytes()
    assert b"AIzaSyTestSecretKey1234567890" not in enc_bytes

    # 3. Replace key & verify effective key updates immediately
    client.put(
        "/api/settings/ai",
        json={"ai_provider": "google_ai_studio", "ai_model": "gemini-2.5-pro", "ai_api_key": "AIzaSyReplacedKeyABCD9999"},
    )
    eff, src = get_effective_api_key("google_ai_studio")
    assert eff == "AIzaSyReplacedKeyABCD9999"
    assert src == "encrypted_local_store"

    # 4. Models endpoint
    mdls = client.get("/api/settings/ai/models?provider=google_ai_studio").json()
    assert any(m["id"] == "gemini-2.5-flash" for m in mdls["models"])

    # 5. Clear key
    clr = client.post("/api/settings/ai/clear?provider=google_ai_studio").json()
    assert clr["api_key_configured"] is False

    # 6. Error classification across all failure modes
    assert classify_ai_error(Exception("400 API_KEY_INVALID")).error_code == "invalid_key"
    assert classify_ai_error(Exception("403 PERMISSION_DENIED revoked")).error_code == "revoked_key"
    assert classify_ai_error(Exception("429 RESOURCE_EXHAUSTED quota exceeded")).error_code == "quota_exhausted"
    rl = classify_ai_error(Exception("429 Too Many Requests rate limit"))
    assert rl.error_code == "rate_limit" and rl.retryable is True
    assert classify_ai_error(Exception("404 model gemini-old is not supported")).error_code == "unsupported_model"
    net = classify_ai_error(TimeoutError("timed out"))
    assert net.error_code == "network_error" and net.retryable is True


def test_lead_rescue_fixes_and_all_6_ai_modules(client: TestClient):
    # Ensure AI provider is offline ('none') so deterministic analytical engines run without external network
    client.put("/api/settings/ai", json={"ai_provider": "none", "ai_model": ""})

    boot = client.post("/api/demo/bootstrap").json()
    ws_id = boot["workspace_id"]
    datasets = client.get(f"/api/datasets?workspace_id={ws_id}").json()
    ads_ds = next(d for d in datasets if d["detected_category"] == "digital_advertising")
    crm_ds = next(d for d in datasets if "CRM & Lead Pipeline" in d["name"])
    comm_ds = next(d for d in datasets if "Customer Communication" in d["name"])

    # Import comm contacts so Communication AI Strategist has real workspace contacts
    client.post("/api/communication/contacts/import", json={"dataset_id": comm_ds["id"]})

    # Run a forecast first so Forecasting AI Assistant has real backtested data
    client.post("/api/forecasting/run", json={"dataset_id": ads_ds["id"], "target_metric": "revenue", "horizon_days": 30})

    # --- LEAD RESCUE FIXES & ACTIONS ---
    lead_res = client.post("/api/leads/analyze", json={"dataset_id": comm_ds["id"], "hot_threshold": 75, "warm_threshold": 45}).json()
    assert lead_res["applicable"] is True
    assert len(lead_res["rescue_opportunities"]) >= 1
    target_lead = lead_res["rescue_opportunities"][0]
    lead_id = target_lead["id"]
    assert target_lead["recommended_action"]

    # Priority update + persistence across re-analysis
    pr = client.patch(f"/api/leads/{lead_id}", json={"priority": "low", "rescue_status": "contacted"})
    assert pr.status_code == 200
    assert pr.json()["priority"] == "low"
    assert pr.json()["rescue_status"] == "contacted"

    lead_res2 = client.post("/api/leads/analyze", json={"dataset_id": comm_ds["id"]}).json()
    same_lead = next(l for l in lead_res2["leads"] if l["id"] == lead_id)
    assert same_lead["priority"] == "low"
    assert same_lead["rescue_status"] == "contacted"

    # Create follow-up task + WhatsApp draft
    tk = client.post(f"/api/leads/{lead_id}/create-task", json={"due_note": "Call tomorrow"}).json()
    assert tk["status"] == "open"
    wa_draft = client.post("/api/leads/draft-message", json={"lead_id": lead_id, "channel": "whatsapp", "tone": "friendly"}).json()
    assert "null" not in wa_draft["body"].lower()

    # Exclude lead -> disappears from rescue_opportunities
    ex = client.patch(f"/api/leads/{lead_id}", json={"rescue_status": "excluded"}).json()
    assert ex["rescue_flag"] is False

    # --- SHARED AI ASSISTANT ACROSS ALL 6 MODULES ---
    # 1. Analyst
    r1 = client.post("/api/ai/assistant", json={"module": "analyst", "workspace_id": ws_id, "dataset_id": ads_ds["id"], "question": "Which campaign is best?"}).json()
    assert r1["answer"] and len(r1["evidence"]) > 0

    # 2. Forecasting
    r2 = client.post("/api/ai/assistant", json={"module": "forecasting", "workspace_id": ws_id, "dataset_id": ads_ds["id"], "question": "How accurate is this forecast?"}).json()
    assert "RMSE" in r2["answer"] or "forecast" in r2["answer"].lower()

    # 3. Campaigns + create optimization task
    r3 = client.post("/api/ai/assistant", json={"module": "campaigns", "workspace_id": ws_id, "dataset_id": ads_ds["id"], "question": "Which campaign needs budget or optimization?"}).json()
    assert r3.get("proposed_task")
    ctk = client.post("/api/campaigns/create-task", json={"workspace_id": ws_id, **r3["proposed_task"]}).json()
    assert ctk["status"] == "open"

    # 4. Automation Studio AI Workflow Proposal
    r4 = client.post(
        "/api/ai/assistant",
        json={"module": "automation", "workspace_id": ws_id, "question": "Whenever a new lead is uploaded with a score above 85, create a high-priority follow-up task and email draft."},
    ).json()
    pw = r4["proposed_workflow"]
    assert pw["trigger_type"] == "lead_score_threshold"
    assert pw["conditions"][0]["value"] == 85
    assert pw["require_approval"] is True

    # 5. Lead Rescue AI
    r5 = client.post("/api/ai/assistant", json={"module": "lead_rescue", "workspace_id": ws_id, "dataset_id": crm_ds["id"], "question": "Which leads should I contact first?"}).json()
    assert r5["answer"] and len(r5["recommendations"]) > 0

    # 6. Personalized Communication AI Strategist
    r6 = client.post("/api/ai/assistant", json={"module": "communication", "workspace_id": ws_id, "question": "What is the best communication strategy?"}).json()
    sr = r6["strategy_recommendation"]
    assert sr["recommended_channel"] in ("email", "whatsapp")
    assert sr["estimated_eligible_count"] >= 1
    assert sr["suggested_whatsapp_message"]
