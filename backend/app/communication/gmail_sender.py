from __future__ import annotations

import base64
from datetime import datetime, timezone
from email.message import EmailMessage
import re
from typing import Any
import httpx
from sqlalchemy.orm import Session

from app.communication.gmail_oauth import APPROVED_GMAIL_ACCOUNTS, get_account_token, get_valid_gmail_access_token
from app.communication.gmail_smtp import get_smtp_credentials, send_email_via_gmail_smtp
from app.communication.providers import ProviderSendResult
from app.models.models import GmailSenderAccount


def sanitize_email_html(raw_html: str) -> str:
    """Remove dangerous HTML elements/attributes while preserving formatting."""
    if not raw_html:
        return ""
    cleaned = re.sub(r"<\s*(script|iframe|object|embed|form)[^>]*>.*?<\s*/\s*\1\s*>", "", raw_html, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"\s+on[a-z]+\s*=\s*(['\"]).*?\1", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"javascript\s*:", "", cleaned, flags=re.IGNORECASE)
    return cleaned


def build_mime_raw_b64(
    sender_email: str,
    sender_name: str,
    to_email: str,
    subject: str,
    body_text: str,
    body_html: str = "",
    cc_emails: str = "",
    bcc_emails: str = "",
    headers: dict[str, str] | None = None,
) -> str:
    msg = EmailMessage()
    msg["From"] = f"{sender_name} <{sender_email}>" if sender_name else sender_email
    msg["To"] = to_email
    if cc_emails.strip():
        msg["Cc"] = cc_emails.strip()
    if bcc_emails.strip():
        msg["Bcc"] = bcc_emails.strip()
    msg["Subject"] = subject
    if headers:
        for k, v in headers.items():
            msg[k] = v

    msg.set_content(body_text or "")
    if body_html:
        msg.add_alternative(sanitize_email_html(body_html), subtype="html")

    raw_bytes = msg.as_bytes()
    return base64.urlsafe_b64encode(raw_bytes).decode("ascii")


def send_email_via_gmail_api(
    db: Session,
    sender_email: str,
    sender_name: str,
    to_email: str,
    subject: str,
    body_text: str,
    body_html: str = "",
    cc_emails: str = "",
    bcc_emails: str = "",
    headers: dict[str, str] | None = None,
) -> ProviderSendResult:
    """Send one real email via Gmail REST API using the selected sender account's OAuth token."""
    email_lower = sender_email.strip().lower()
    try:
        access_token = get_valid_gmail_access_token(db, email_lower)
    except ValueError as exc:
        return ProviderSendResult(
            success=False,
            delivery_status="failed",
            provider_name="gmail_api",
            error_message=str(exc),
        )

    raw_b64 = build_mime_raw_b64(
        sender_email=email_lower,
        sender_name=sender_name,
        to_email=to_email,
        subject=subject,
        body_text=body_text,
        body_html=body_html,
        cc_emails=cc_emails,
        bcc_emails=bcc_emails,
        headers=headers,
    )

    acct = db.query(GmailSenderAccount).filter(GmailSenderAccount.account_email == email_lower).first()

    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                },
                json={"raw": raw_b64},
            )
    except Exception as exc:
        err = f"Gmail API network error: {type(exc).__name__}: {exc}"
        if acct:
            acct.last_error = err
            db.commit()
        return ProviderSendResult(False, "failed", "gmail_api", error_message=err)

    if resp.status_code == 401:
        if acct:
            acct.status = "token_expired"
            acct.last_error = "Gmail OAuth token unauthorized or expired (HTTP 401). Please Reconnect Gmail."
            db.commit()
        return ProviderSendResult(False, "failed", "gmail_api", error_message="Gmail OAuth token expired or unauthorized (HTTP 401).")

    if resp.status_code == 429 or (
        resp.status_code == 403 and ("rateLimitExceeded" in resp.text or "quota" in resp.text.lower())
    ):
        err = f"Gmail API quota / rate limit exceeded (HTTP {resp.status_code})."
        if acct:
            acct.last_error = err
            db.commit()
        return ProviderSendResult(False, "failed", "gmail_api", error_message=err)

    if resp.status_code >= 400:
        err = f"Gmail API error (HTTP {resp.status_code}): {resp.text[:250]}"
        if acct:
            acct.last_error = err
            db.commit()
        return ProviderSendResult(False, "failed", "gmail_api", error_message=err)

    data: dict[str, Any] = resp.json()
    gmail_msg_id = str(data.get("id") or "")
    if acct:
        acct.last_sent_at = datetime.now(timezone.utc)
        acct.last_error = ""
        db.commit()

    return ProviderSendResult(
        success=True,
        delivery_status="accepted_by_gmail",
        provider_name="gmail_api",
        provider_message_id=gmail_msg_id,
        is_simulated=False,
    )


def validate_approved_gmail_sender_ready(db: Session, sender_email: str) -> str:
    """Ensure the selected approved Gmail account is ready via SMTP (primary) or OAuth (alternative)."""
    email_lower = sender_email.strip().lower()
    if email_lower not in APPROVED_GMAIL_ACCOUNTS:
        raise ValueError(f"'{sender_email}' is not an approved Gmail sender account.")

    acct = db.query(GmailSenderAccount).filter(GmailSenderAccount.account_email == email_lower).first()
    smtp_creds = get_smtp_credentials(email_lower)
    if acct and smtp_creds and acct.smtp_configured and acct.auth_method == "smtp":
        if acct.status != "connected" or acct.smtp_username.lower() != email_lower:
            raise ValueError(
                f"Gmail SMTP account '{email_lower}' is not verified/connected. "
                "Run Test SMTP Connection in Settings -> Email Configuration -> SMTP Sender Accounts."
            )
        return "smtp"

    # Alternative fallback: Google OAuth 2.0 when App Password is not configured
    if get_account_token(email_lower):
        get_valid_gmail_access_token(db, email_lower)
        return "oauth"

    raise ValueError(
        f"Gmail sender '{email_lower}' is not connected. "
        "Configure its Google App Password in Settings -> Email Configuration -> SMTP Sender Accounts."
    )


def send_email_via_approved_gmail(
    db: Session,
    sender_email: str,
    sender_name: str,
    to_email: str,
    subject: str,
    body_text: str,
    body_html: str = "",
    cc_emails: str = "",
    bcc_emails: str = "",
    headers: dict[str, str] | None = None,
) -> ProviderSendResult:
    """Send real email via Gmail SMTP (primary) or Gmail OAuth API (alternative)."""
    email_lower = sender_email.strip().lower()
    try:
        method = validate_approved_gmail_sender_ready(db, email_lower)
    except ValueError as exc:
        return ProviderSendResult(False, "failed", "gmail_smtp", error_message=str(exc))

    if method == "smtp":
        return send_email_via_gmail_smtp(
            db=db,
            sender_email=email_lower,
            sender_name=sender_name,
            to_email=to_email,
            subject=subject,
            body_text=body_text,
            body_html=body_html,
            cc_emails=cc_emails,
            bcc_emails=bcc_emails,
            headers=headers,
        )

    return send_email_via_gmail_api(
        db=db,
        sender_email=email_lower,
        sender_name=sender_name,
        to_email=to_email,
        subject=subject,
        body_text=body_text,
        body_html=body_html,
        cc_emails=cc_emails,
        bcc_emails=bcc_emails,
        headers=headers,
    )
