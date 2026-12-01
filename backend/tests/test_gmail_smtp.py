from __future__ import annotations

import json
import smtplib
from fastapi.testclient import TestClient


class _FakeSMTP:
    """In-memory mock of smtplib.SMTP for verifying STARTTLS, auth, and per-account sends."""

    calls: list[dict] = []
    fail_login_for: set[str] = set()
    refuse_recipient: str | None = None

    def __init__(self, host: str, port: int, timeout: int = 15):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.tls_started = False
        self.logged_in_user = ""

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def ehlo(self):
        return (250, b"OK")

    def starttls(self, context=None):
        self.tls_started = True
        return (220, b"Ready to start TLS")

    def login(self, user: str, password: str):
        if user in self.fail_login_for:
            raise smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted.")
        self.logged_in_user = user
        self.calls.append(
            {
                "action": "login",
                "host": self.host,
                "port": self.port,
                "tls": self.tls_started,
                "user": user,
                "password": password,
            }
        )
        return (235, b"2.7.0 Accepted")

    def send_message(self, msg, from_addr: str = "", to_addrs=None):
        to_list = list(to_addrs or [])
        if self.refuse_recipient and self.refuse_recipient in to_list:
            raise smtplib.SMTPRecipientsRefused({self.refuse_recipient: (550, b"5.1.1 User Unknown")})
        self.calls.append(
            {
                "action": "send",
                "user": self.logged_in_user,
                "from_addr": from_addr,
                "from_header": msg["From"],
                "to_addrs": to_list,
                "subject": msg["Subject"],
                "message_id": msg["Message-ID"],
            }
        )
        return {}


def test_gmail_smtp_account_auth_and_security(client: TestClient, monkeypatch) -> None:
    import app.communication.gmail_smtp as gmail_smtp

    _FakeSMTP.calls = []
    _FakeSMTP.fail_login_for = set()
    _FakeSMTP.refuse_recipient = None
    monkeypatch.setattr(gmail_smtp.smtplib, "SMTP", _FakeSMTP)

    # Removed/unapproved accounts must be rejected
    for bad in ("vjx001917@gmail.com", "harirx15@gmail.com"):
        assert (
            client.put(
                f"/api/communication/gmail/accounts/{bad}/smtp",
                json={"smtp_username": bad, "app_password": "abcd efgh ijkl mnop"},
            ).status_code
            == 400
        )

    # Reject mismatched username
    r_mismatch = client.put(
        "/api/communication/gmail/accounts/harirk15112003@gmail.com/smtp",
        json={"smtp_username": "other@gmail.com", "app_password": "abcd efgh ijkl mnop"},
    )
    assert r_mismatch.status_code == 400
    assert "does not match" in r_mismatch.json()["detail"].lower()

    # Reject short/invalid App Password
    r_short = client.put(
        "/api/communication/gmail/accounts/harirk15112003@gmail.com/smtp",
        json={"smtp_username": "harirk15112003@gmail.com", "app_password": "short"},
    )
    assert r_short.status_code == 422

    # Save 16-char App Password (with spaces)
    r_save = client.put(
        "/api/communication/gmail/accounts/harirk15112003@gmail.com/smtp",
        json={"smtp_username": "harirk15112003@gmail.com", "app_password": "hari 1511 2003 abcd"},
    )
    assert r_save.status_code == 200, r_save.text
    assert r_save.json()["smtp_host"] == "smtp.gmail.com"
    assert r_save.json()["smtp_port"] == 587
    assert r_save.json()["smtp_encryption"] == "STARTTLS"

    # Auth failure check
    _FakeSMTP.fail_login_for = {"harirk15112003@gmail.com"}
    r_fail = client.post("/api/communication/gmail/accounts/harirk15112003@gmail.com/smtp/test")
    assert r_fail.status_code == 200
    assert r_fail.json()["connected"] is False
    assert r_fail.json()["status"] == "error"

    # Fix auth and test connection
    _FakeSMTP.fail_login_for = set()
    t1 = client.post("/api/communication/gmail/accounts/harirk15112003@gmail.com/smtp/test")
    assert t1.status_code == 200 and t1.json()["connected"] is True

    # App password must NEVER appear in API responses
    acc_dump = json.dumps(client.get("/api/communication/gmail/accounts").json())
    assert "hari15112003abcd" not in acc_dump

    # Send test email
    ws = client.post("/api/workspaces", json={"name": "SMTP Test Workspace"}).json()
    s1 = client.post(
        "/api/communication/gmail/accounts/harirk15112003@gmail.com/test-send",
        json={"workspace_id": ws["id"], "to_email": "customer1@example.com", "subject": "Test Hari SMTP"},
    )
    assert s1.status_code == 200 and s1.json()["delivery_status"] == "accepted_by_smtp"

    send_events = [c for c in _FakeSMTP.calls if c["action"] == "send"]
    assert len(send_events) == 1
    assert send_events[0]["from_addr"] == "harirk15112003@gmail.com"


def test_gmail_smtp_multi_recipient_failures_duplicate_prevention_and_activity(client: TestClient, monkeypatch) -> None:
    import app.communication.gmail_smtp as gmail_smtp

    _FakeSMTP.calls = []
    _FakeSMTP.fail_login_for = set()
    _FakeSMTP.refuse_recipient = "bad.bounce@example.com"
    monkeypatch.setattr(gmail_smtp.smtplib, "SMTP", _FakeSMTP)

    assert (
        client.put(
            "/api/communication/gmail/accounts/harirk15112003@gmail.com/smtp",
            json={"smtp_username": "harirk15112003@gmail.com", "app_password": "aaaa bbbb cccc dddd"},
        ).status_code
        == 200
    )
    assert client.post("/api/communication/gmail/accounts/harirk15112003@gmail.com/smtp/test").json()["connected"] is True

    ws = client.post("/api/workspaces", json={"name": "SMTP Bulk Workspace"}).json()
    ws_id = ws["id"]

    man = client.post(
        "/api/communication/contacts/manual-entry",
        json={
            "workspace_id": ws_id,
            "raw_emails": "ok.lead@example.com, bad.bounce@example.com, badformat",
            "email_consent": "opted_in",
            "save_contacts": True,
        },
    )
    assert man.status_code == 200
    assert man.json()["invalid_count"] == 1
    assert man.json()["eligible_count"] == 2

    res = client.post(
        "/api/communication/composer/send-direct",
        json={
            "workspace_id": ws_id,
            "sender_email": "harirk15112003@gmail.com",
            "to_emails": ["ok.lead@example.com", "bad.bounce@example.com"],
            "cc_emails": "audit@example.com",
            "subject": "SMTP Campaign Update",
            "body_text": "Hello,\n\nImportant update.\n\nUnsubscribe anytime.",
            "manual_email_consent": "opted_in",
            "confirm_send": True,
        },
    )
    assert res.status_code == 200, res.text
    rdata = res.json()
    assert rdata["accepted_by_provider"] == 1
    assert rdata["failed"] == 1
    camp_id = rdata["campaign_id"]

    resend = client.post(f"/api/communication/campaigns/{camp_id}/send")
    assert resend.status_code == 400 or resend.json().get("attempted", 0) == 0

    act = client.get("/api/communication/activity", params={"workspace_id": ws_id, "campaign_id": camp_id}).json()
    statuses = {item["recipient_email"]: item["status_label"] for item in act["items"]}
    assert statuses["ok.lead@example.com"] == "Accepted by SMTP"
    assert statuses["bad.bounce@example.com"] == "Failed"

    rem = client.delete("/api/communication/gmail/accounts/harirk15112003@gmail.com/smtp")
    assert rem.status_code == 200
    assert rem.json()["smtp_configured"] is False
