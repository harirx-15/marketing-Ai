from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient

from app.communication.providers import EMAIL_PROVIDERS, BaseEmailProvider, ProviderSendResult


class MockWorkingEmailProvider(BaseEmailProvider):
    name = "mock_smtp"

    def __init__(self, fail_for_email: str | None = None):
        self.sent_messages: list[dict] = []
        self.fail_for_email = fail_for_email

    def is_configured(self) -> tuple[bool, str]:
        return True, "Mock provider configured for testing."

    def send_email(self, sender_name, sender_email, to_email, subject, body_text, body_html, headers=None) -> ProviderSendResult:
        if self.fail_for_email and to_email == self.fail_for_email:
            return ProviderSendResult(False, "failed", self.name, error_message="Simulated 550 mailbox unavailable")
        msg_id = f"mock-{len(self.sent_messages) + 1}"
        self.sent_messages.append({"to": to_email, "subject": subject, "body_text": body_text, "msg_id": msg_id})
        return ProviderSendResult(True, "accepted_by_provider", self.name, provider_message_id=msg_id)


def test_full_communication_pipeline_20_cases(client: TestClient):
    # Workspace creation & isolation check
    ws1 = client.post("/api/workspaces", json={"name": "Agency Client One", "currency": "INR"}).json()
    ws2 = client.post("/api/workspaces", json={"name": "Agency Client Two", "currency": "USD"}).json()

    # 1. Upload valid customer CSV with custom column names, invalid email, duplicate, no-consent, unsubscribed, missing fields
    csv_content = (
        "full_name,email_id,mobile_number,organization,city,product_interest,customer_status,previous_interactions,email_consent,sms_consent,whatsapp_opt_in,unsubscribe_status\n"
        "Rahul Sharma,rahul@example-test.invalid,9876543210,ABC Technologies,Chennai,Industrial packaging machinery,Interested,Requested a quotation,Yes,Yes,Yes,No\n"
        "Priya Nair,priya@example-test.invalid,+919811122334,Southern Foods,Chennai,Carton sealers,Interested,,Yes,No,Yes,No\n"
        "NoName,,9820011223,Unknown Co,Mumbai,CRM Automation,New,,Yes,Yes,No,No\n"
        "Bad Email,not-an-email,123,Bad Co,Delhi,SEO,New,,Yes,No,No,No\n"
        "Rahul Duplicate,rahul@example-test.invalid,9876543210,ABC Technologies,Chennai,Industrial packaging machinery,Interested,Requested a quotation,Yes,Yes,Yes,No\n"
        "No Consent User,noconsent@example-test.invalid,9833344556,Silent Ltd,Pune,Analytics,New,,No,No,No,No\n"
        "Unsub User,unsub@example-test.invalid,9844455667,Left Corp,Bengaluru,Email Tools,Converted,,Yes,Yes,No,Yes\n"
    )
    up = client.post(
        "/api/datasets/upload",
        data={"workspace_id": str(ws1["id"]), "name": "Test Customer List"},
        files={"file": ("customers.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert up.status_code == 201
    ds = up.json()

    # 2 & 3. Auto-detect & manually remap column preview
    prev = client.post(
        "/api/communication/contacts/preview-dataset",
        json={"dataset_id": ds["id"], "column_overrides": {"email": "email_id", "phone": "mobile_number"}},
    ).json()
    assert prev["detected_mapping"]["email"] == "email_id"
    assert prev["detected_mapping"]["lead_name"] == "full_name"
    assert prev["stats"]["invalid_emails"] >= 1
    assert prev["stats"]["duplicate_contacts"] >= 1
    assert prev["stats"]["email_eligible"] == 2  # Rahul & Priya only!

    # Import contacts into ws1
    imp = client.post(
        "/api/communication/contacts/import",
        json={"dataset_id": ds["id"], "column_overrides": {"email": "email_id", "phone": "mobile_number"}},
    ).json()
    assert imp["imported"] == 6  # 7 rows - 1 exact email duplicate skipped
    assert imp["duplicates_skipped"] == 1
    assert imp["suppressed_added"] >= 1  # unsub@example-test.invalid

    # 20. Verify workspace separation (ws2 has 0 contacts)
    assert len(client.get(f"/api/communication/contacts?workspace_id={ws2['id']}").json()) == 0
    ws1_contacts = client.get(f"/api/communication/contacts?workspace_id={ws1['id']}").json()
    assert len(ws1_contacts) == 6

    # 8 & 9. Standalone personalized email generation & missing-field safety
    rahul = next(c for c in ws1_contacts if "Rahul" in c["full_name"])
    gen_rahul = client.post(
        "/api/communication/ai/generate-email",
        json={
            "workspace_id": ws1["id"],
            "contact_id": rahul["id"],
            "campaign_type": "follow_up",
            "brand_name": "FlowPack Team",
            "cta": "Would you be available for a short discussion this week?",
        },
    ).json()
    assert "Hi Rahul," in gen_rahul["body_text"]
    assert "ABC Technologies" in gen_rahul["body_text"]
    assert "Industrial packaging machinery" in gen_rahul["body_text"]
    assert "null" not in gen_rahul["body_text"].lower()
    assert "undefined" not in gen_rahul["body_text"].lower()

    noname_c = next(c for c in ws1_contacts if c["full_name"] == "NoName")
    gen_missing = client.post(
        "/api/communication/ai/generate-email",
        json={
            "workspace_id": ws1["id"],
            "customer_override": {"first_name": "", "company_name": "", "email": "x@example-test.invalid"},
            "campaign_type": "welcome",
            "brand_name": "FlowPack Team",
        },
    ).json()
    assert "Hello," in gen_missing["body_text"]
    assert "null" not in gen_missing["body_text"].lower()

    # 6 & 7. Targeting preview excludes no-consent and unsubscribed contacts
    targ = client.post(
        "/api/communication/targeting/preview",
        json={"workspace_id": ws1["id"], "channel": "email", "message_category": "promotional", "targeting": {"location": "Chennai"}},
    ).json()
    assert targ["eligible_count"] == 2

    # 10. Create campaign & preview all recipients
    camp = client.post(
        "/api/communication/campaigns",
        json={
            "workspace_id": ws1["id"],
            "dataset_id": ds["id"],
            "channel": "email",
            "name": "Chennai Packaging Follow-up",
            "campaign_type": "follow_up",
            "message_category": "promotional",
            "brand_name": "FlowPack Team",
            "cta": "Reply to schedule a demo",
            "targeting": {"location": "Chennai"},
        },
    ).json()
    camp_id = camp["id"]
    detail = client.get(f"/api/communication/campaigns/{camp_id}").json()
    assert len(detail["recipients"]) == 2
    assert all(r["validation_status"] == "valid" for r in detail["recipients"])

    # Edit individual recipient
    first_rec = detail["recipients"][0]
    edit_res = client.patch(
        f"/api/communication/campaigns/{camp_id}/recipients/{first_rec['id']}",
        json={"subject": "Edited Personalized Subject for Rahul"},
    )
    assert edit_res.status_code == 200

    # Configure mock email provider with simulated failure for Priya
    mock_prov = MockWorkingEmailProvider(fail_for_email="priya@example-test.invalid")
    EMAIL_PROVIDERS["mock_smtp"] = mock_prov
    client.put(
        "/api/communication/settings",
        json={
            "workspace_id": ws1["id"],
            "channel": "email",
            "provider_name": "mock_smtp",
            "sender_name": "FlowPack Team",
            "sender_email": "team@flowpack.example",
        },
    )

    # 11. Send a test email through configured provider
    test_res = client.post(
        "/api/communication/send-test-email",
        json={"workspace_id": ws1["id"], "to_email": "qa@example-test.invalid"},
    ).json()
    assert test_res["success"] is True
    assert test_res["delivery_status"] == "accepted_by_provider"

    # Approve recipients & campaign
    client.post(f"/api/communication/campaigns/{camp_id}/recipients/bulk", json={"action": "approve_all_valid"})
    app_res = client.post(f"/api/communication/campaigns/{camp_id}/approve", json={"approved_by": "QA Lead"})
    assert app_res.status_code == 200

    # 12, 13, 14. Send approved campaign -> Rahul succeeds, Priya fails (simulated provider failure)
    send_res = client.post(f"/api/communication/campaigns/{camp_id}/send").json()
    assert send_res["accepted_by_provider"] == 1
    assert send_res["failed"] == 1
    assert send_res["status"] == "partially_failed"

    # 15 & 16. Fix provider failure and retry -> only Priya retried, Rahul NOT sent twice!
    mock_prov.fail_for_email = None
    retry_res = client.post(f"/api/communication/campaigns/{camp_id}/retry").json()
    assert retry_res["attempted"] == 1
    assert retry_res["accepted_by_provider"] == 1
    assert retry_res["status"] == "completed"
    # Second full send call must send 0 (duplicate-send prevention)
    dup_send = client.post(f"/api/communication/campaigns/{camp_id}/send").json()
    assert dup_send["attempted"] == 0

    # 18. Webhook event processing (delivered + opened + clicked)
    rahul_msg_id = mock_prov.sent_messages[1]["msg_id"]  # index 0 was test email, 1 was Rahul
    wh1 = client.post("/api/communication/webhooks/mock_smtp", json={"message_id": rahul_msg_id, "event": "delivered"}).json()
    assert wh1["processed"] is True
    assert wh1["delivery_status"] == "delivered"
    client.post("/api/communication/webhooks/mock_smtp", json={"message_id": rahul_msg_id, "event": "opened"})
    client.post("/api/communication/webhooks/mock_smtp", json={"message_id": rahul_msg_id, "event": "clicked"})

    # Campaign analytics & CSV export
    an = client.get(f"/api/communication/analytics/{ws1['id']}").json()
    assert an["totals"]["delivered"] >= 1
    assert an["totals"]["opens"] >= 1
    assert an["totals"]["clicks"] >= 1
    csv_exp = client.get(f"/api/communication/campaigns/{camp_id}/export")
    assert csv_exp.status_code == 200
    assert "recipient_email" in csv_exp.text

    # 19. Unsubscribe link handling
    updated_detail = client.get(f"/api/communication/campaigns/{camp_id}").json()
    # Fetch unsubscribe token via DB or check suppression after hitting endpoint
    from app.database.session import SessionLocal
    from app.models.models import CampaignRecipient
    db = SessionLocal()
    try:
        rec_row = db.query(CampaignRecipient).filter(CampaignRecipient.campaign_id == camp_id, CampaignRecipient.recipient_email == "rahul@example-test.invalid").first()
        tok = rec_row.unsubscribe_token
    finally:
        db.close()
    unsub_page = client.get(f"/api/communication/unsubscribe/{tok}")
    assert unsub_page.status_code == 200
    assert "unsubscribed" in unsub_page.text.lower()
    sups = client.get(f"/api/communication/suppression?workspace_id={ws1['id']}").json()
    assert any(s["normalized_value"] == "rahul@example-test.invalid" for s in sups)

    # 17. Scheduled campaign processing
    sched_camp = client.post(
        "/api/communication/campaigns",
        json={
            "workspace_id": ws1["id"],
            "channel": "sms",
            "name": "Scheduled SMS Test",
            "campaign_type": "follow_up",
            "message_category": "promotional",
            "cta": "Reply YES",
        },
    ).json()
    client.post(f"/api/communication/campaigns/{sched_camp['id']}/recipients/bulk", json={"action": "approve_all_valid"})
    client.post(f"/api/communication/campaigns/{sched_camp['id']}/approve", json={"approved_by": "QA"})
    past_due = (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat()
    client.post(f"/api/communication/campaigns/{sched_camp['id']}/schedule", json={"scheduled_at": past_due})
    proc = client.post("/api/communication/scheduler/process").json()
    assert proc["processed_campaigns"] >= 1

    # WhatsApp configuration status check (unconfigured -> configuration_required)
    wa_settings = client.get(f"/api/communication/settings?workspace_id={ws1['id']}").json()["whatsapp"]
    assert wa_settings["status"] == "configuration_required"

    # Automation journey workflow preset creation & execution
    wf = client.post(
        "/api/communication/journeys/preset",
        json={"workspace_id": ws1["id"], "preset_key": "follow_up_24h", "require_approval": True},
    ).json()
    j_res = client.post(f"/api/communication/journeys/{wf['id']}/run?dry_run=true").json()
    assert j_res["status"] == "dry_run"
