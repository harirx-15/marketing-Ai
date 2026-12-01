from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
from email import message_from_bytes
import io
import json
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
import pandas as pd


class _FakeHttpResponse:
    def __init__(self, status_code: int, payload: dict):
        self.status_code = status_code
        self._payload = payload
        self.text = json.dumps(payload)

    def json(self) -> dict:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def _configure_oauth_env(monkeypatch) -> None:
    from app.core.config import get_settings

    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_SECRET", "test-google-client-secret")
    monkeypatch.setenv("GOOGLE_OAUTH_REDIRECT_URI", "http://127.0.0.1:8000/api/communication/gmail/callback")
    get_settings.cache_clear()


def _connect_account(client: TestClient, monkeypatch, expected_email: str, token_email: str, access_token: str, refresh_token: str):
    import app.communication.gmail_oauth as gmail_oauth

    _configure_oauth_env(monkeypatch)
    r_conn = client.post(f"/api/communication/gmail/accounts/{expected_email}/connect")
    assert r_conn.status_code == 200, r_conn.text
    parsed_url = urlparse(r_conn.json()["auth_url"])
    state = parse_qs(parsed_url.query)["state"][0]

    class _FakeOAuthClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, data=None, **kwargs):
            return _FakeHttpResponse(
                200,
                {
                    "access_token": access_token,
                    "refresh_token": refresh_token,
                    "expires_in": 3600,
                    "scope": "https://www.googleapis.com/auth/gmail.send https://www.googleapis.com/auth/userinfo.email",
                },
            )

        def get(self, url, headers=None, **kwargs):
            return _FakeHttpResponse(200, {"email": token_email, "verified_email": True})

    monkeypatch.setattr(gmail_oauth.httpx, "Client", _FakeOAuthClient)
    return client.get(
        "/api/communication/gmail/callback",
        params={"code": "fake-auth-code", "state": state, "format": "json"},
    )


def test_gmail_oauth_accounts_isolation_and_identity_verification(client: TestClient, monkeypatch) -> None:
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", "")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_SECRET", "")
    from app.core.config import get_settings

    get_settings.cache_clear()

    r_list = client.get("/api/communication/gmail/accounts")
    assert r_list.status_code == 200
    data = r_list.json()
    assert data["approved_accounts"] == ["harirk15112003@gmail.com"]
    assert data["oauth_configured"] is False
    assert all(not a["connected"] for a in data["accounts"])

    # Removed/unapproved accounts must be rejected
    for bad in ("vjx001917@gmail.com", "harirx15@gmail.com", "attacker@gmail.com"):
        assert client.post(f"/api/communication/gmail/accounts/{bad}/connect").status_code == 400

    # Identity mismatch must be rejected
    r_mismatch = _connect_account(
        client,
        monkeypatch,
        expected_email="harirk15112003@gmail.com",
        token_email="other@gmail.com",
        access_token="tok-wrong",
        refresh_token="ref-wrong",
    )
    assert r_mismatch.status_code == 400
    assert "identity mismatch" in r_mismatch.json()["detail"].lower()

    # Valid connection for harirk15112003@gmail.com
    r1 = _connect_account(
        client,
        monkeypatch,
        expected_email="harirk15112003@gmail.com",
        token_email="harirk15112003@gmail.com",
        access_token="access-hari-1",
        refresh_token="refresh-hari-1",
    )
    assert r1.status_code == 200
    assert r1.json()["verified_email"] == "harirk15112003@gmail.com"

    # Tokens must never leak in API responses
    after = client.get("/api/communication/gmail/accounts").json()
    raw_dump = json.dumps(after)
    assert "access-hari-1" not in raw_dump
    assert "refresh-hari-1" not in raw_dump
    assert all(a["connected"] is True and a["has_token"] is True for a in after["accounts"])


def test_gmail_token_refresh_and_oauth_fallback_send(client: TestClient, monkeypatch) -> None:
    import app.communication.gmail_oauth as gmail_oauth
    import app.communication.gmail_sender as gmail_sender

    _configure_oauth_env(monkeypatch)
    assert (
        _connect_account(
            client,
            monkeypatch,
            "harirk15112003@gmail.com",
            "harirk15112003@gmail.com",
            "access-hari-initial",
            "refresh-hari-secret",
        ).status_code
        == 200
    )

    # Expire token in encrypted token store so refresh flow runs
    tok = gmail_oauth.get_account_token("harirk15112003@gmail.com")
    assert tok is not None
    tok["expires_at"] = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    gmail_oauth.save_account_token("harirk15112003@gmail.com", tok)

    sent_calls: list[dict] = []

    class _UnifiedHttpClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, data=None, headers=None, json=None, **kwargs):
            if "oauth2.googleapis.com/token" in url:
                assert data["refresh_token"] == "refresh-hari-secret"
                return _FakeHttpResponse(200, {"access_token": "access-hari-refreshed", "expires_in": 3600})
            raw_bytes = base64.urlsafe_b64decode(json["raw"] + "==")
            msg = message_from_bytes(raw_bytes)
            sent_calls.append(
                {
                    "auth": headers["Authorization"],
                    "from": msg["From"],
                    "to": msg["To"],
                    "cc": msg.get("Cc", ""),
                    "subject": msg["Subject"],
                }
            )
            return _FakeHttpResponse(200, {"id": f"gmail-msg-{len(sent_calls)}"})

    monkeypatch.setattr(gmail_oauth.httpx, "Client", _UnifiedHttpClient)
    monkeypatch.setattr(gmail_sender.httpx, "Client", _UnifiedHttpClient)

    ws = client.post("/api/workspaces", json={"name": "OAuth Fallback Agency"}).json()

    t1 = client.post(
        "/api/communication/gmail/accounts/harirk15112003@gmail.com/test-send",
        json={"workspace_id": ws["id"], "to_email": "lead1@example.com", "subject": "Hello from Hari", "body_text": "Body 1"},
    )
    assert t1.status_code == 200, t1.text
    assert t1.json()["delivery_status"] == "accepted_by_gmail"
    assert t1.json()["provider_message_id"] == "gmail-msg-1"

    assert len(sent_calls) == 1
    assert sent_calls[0]["auth"] == "Bearer access-hari-refreshed"
    assert "harirk15112003@gmail.com" in sent_calls[0]["from"]


def test_excel_manual_modes_composer_suppression_quota_and_activity(client: TestClient, monkeypatch) -> None:
    import app.communication.gmail_sender as gmail_sender

    _configure_oauth_env(monkeypatch)
    assert (
        _connect_account(
            client,
            monkeypatch,
            "harirk15112003@gmail.com",
            "harirk15112003@gmail.com",
            "access-hari-send",
            "refresh-hari-send",
        ).status_code
        == 200
    )

    ws = client.post("/api/workspaces", json={"name": "Mode AB Workspace"}).json()
    ws_id = ws["id"]

    sup = client.post(
        "/api/communication/suppression",
        json={"workspace_id": ws_id, "channel": "email", "value": "dnc.person@example.com", "reason": "unsubscribed"},
    )
    assert sup.status_code in (200, 201)

    # Mode A: Excel (.xlsx) upload with variant headers
    df = pd.DataFrame(
        [
            {"Customer Name": "Asha Nair", "Contact Email": "asha.nair@example.com", "Company": "Veridian", "Product Interest": "Analytics Suite"},
            {"Customer Name": "Blocked User", "Contact Email": "dnc.person@example.com", "Company": "Blocked Co", "Product Interest": "Suite"},
            {"Customer Name": "Duplicate Asha", "Contact Email": "asha.nair@example.com", "Company": "Veridian", "Product Interest": "Analytics Suite"},
            {"Customer Name": "Bad Row", "Contact Email": "not-an-email", "Company": "Bad Co", "Product Interest": "Suite"},
        ]
    )
    xlsx_buf = io.BytesIO()
    df.to_excel(xlsx_buf, index=False)
    xlsx_buf.seek(0)

    up = client.post(
        "/api/datasets/upload",
        data={"workspace_id": str(ws_id)},
        files={"file": ("leads.xlsx", xlsx_buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert up.status_code in (200, 201), up.text
    ds_id = up.json()["id"]

    prev = client.post("/api/communication/contacts/preview-dataset", json={"dataset_id": ds_id})
    assert prev.status_code == 200
    assert prev.json()["detected_mapping"]["email"] == "Contact Email"
    assert prev.json()["stats"]["invalid_emails"] == 1
    assert prev.json()["stats"]["duplicate_contacts"] >= 1

    imp = client.post(
        "/api/communication/contacts/import",
        json={"dataset_id": ds_id, "default_email_consent": "opted_in"},
    )
    assert imp.status_code == 200
    assert imp.json()["imported"] >= 1

    # Mode B: Manual Email Entry
    man = client.post(
        "/api/communication/contacts/manual-entry",
        json={
            "workspace_id": ws_id,
            "raw_emails": "manual1@example.com, dnc.person@example.com; invalid-email\nmanual1@example.com",
            "full_name": "Manual Lead",
            "company_name": "Manual Co",
            "product_interest": "CRM",
            "email_consent": "opted_in",
            "save_contacts": True,
        },
    )
    assert man.status_code == 200
    mdata = man.json()
    assert mdata["invalid_count"] == 1
    assert mdata["duplicate_count"] == 1
    first_entries = {r["email"]: r for r in mdata["recipients"] if not r["is_duplicate"]}
    assert first_entries["manual1@example.com"]["eligible"] is True
    assert first_entries["dnc.person@example.com"]["eligible"] is False

    rw = client.post(
        "/api/communication/ai/rewrite-email",
        json={"workspace_id": ws_id, "subject": "Follow up", "body_text": "Hi there,\n\nWanted to check in.", "tone": "sales_focused"},
    )
    assert rw.status_code == 200
    assert len(rw.json()["body_text"]) > 10

    contacts = client.get(f"/api/communication/contacts?workspace_id={ws_id}").json()
    eligible_ids = [c["id"] for c in contacts if c["eligibility"]["email"]["eligible"]]
    assert len(eligible_ids) >= 2

    conf = client.post(
        "/api/communication/composer/send-direct",
        json={
            "workspace_id": ws_id,
            "sender_email": "harirk15112003@gmail.com",
            "recipient_contact_ids": eligible_ids,
            "to_emails": ["dnc.person@example.com"],
            "cc_emails": "manager@example.com",
            "subject": "Quarterly Review for {{company}}",
            "body_text": "Hi {{name}},\n\nChecking in from MarketingFlow AI.\n\nUnsubscribe anytime.",
            "confirm_send": False,
        },
    )
    assert conf.status_code == 200, conf.text
    assert conf.json()["requires_confirmation"] is True
    assert conf.json()["excluded_count"] >= 1
    assert conf.json()["eligible_count"] >= 2

    draft_res = client.post(
        "/api/communication/composer/send-direct",
        json={
            "workspace_id": ws_id,
            "sender_email": "harirk15112003@gmail.com",
            "recipient_contact_ids": eligible_ids,
            "subject": "Draft Subject",
            "body_text": "Draft Body\n\nUnsubscribe anytime.",
            "save_draft_only": True,
        },
    )
    assert draft_res.status_code == 200
    assert draft_res.json()["status"] == "draft"

    send_idx = {"n": 0}

    class _QuotaMixedClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None, **kwargs):
            send_idx["n"] += 1
            if send_idx["n"] == 1:
                return _FakeHttpResponse(200, {"id": "real-gmail-id-001"})
            return _FakeHttpResponse(429, {"error": {"message": "Rate Limit Exceeded"}})

    monkeypatch.setattr(gmail_sender.httpx, "Client", _QuotaMixedClient)

    sent = client.post(
        "/api/communication/composer/send-direct",
        json={
            "workspace_id": ws_id,
            "sender_email": "harirk15112003@gmail.com",
            "recipient_contact_ids": eligible_ids[:2],
            "to_emails": ["dnc.person@example.com"],
            "cc_emails": "ops@example.com",
            "subject": "Live Send for {{name}}",
            "body_text": "Hi {{name}},\n\nPersonalized update.\n\nUnsubscribe anytime.",
            "confirm_send": True,
        },
    )
    assert sent.status_code == 200, sent.text
    sdata = sent.json()
    assert sdata["accepted_by_provider"] == 1
    assert sdata["failed"] == 1
    camp_id = sdata["campaign_id"]

    resend = client.post(f"/api/communication/campaigns/{camp_id}/send")
    assert resend.status_code == 400 or resend.json().get("attempted", 0) == 0

    act_all = client.get("/api/communication/activity", params={"workspace_id": ws_id, "campaign_id": camp_id}).json()
    assert act_all["total"] >= 3
    labels = {item["status"]: item["status_label"] for item in act_all["items"]}
    assert labels.get("accepted_by_gmail") == "Accepted by Gmail"
    assert "delivered" not in labels

    act_ok = client.get(
        "/api/communication/activity",
        params={"workspace_id": ws_id, "sender_email": "harirk15112003@gmail.com", "status": "accepted_by_gmail"},
    ).json()
    assert act_ok["total"] == 1
    assert act_ok["items"][0]["gmail_message_id"] == "real-gmail-id-001"
    assert act_ok["items"][0]["cc_emails"] == "ops@example.com"

    disc = client.post("/api/communication/gmail/accounts/harirk15112003@gmail.com/disconnect")
    assert disc.status_code == 200
    assert disc.json()["connected"] is False
