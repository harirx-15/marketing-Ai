from __future__ import annotations

from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import make_msgid
import json
from pathlib import Path
import re
import smtplib
import ssl
from typing import Any
from sqlalchemy.orm import Session

from app.ai.key_manager import _get_or_create_fernet
from app.communication.gmail_oauth import (
    APPROVED_GMAIL_ACCOUNTS,
    ensure_approved_gmail_accounts,
    get_account_token,
)
from app.communication.providers import ProviderSendResult
from app.core.config import get_settings
from app.models.models import GmailSenderAccount

GMAIL_SMTP_HOST = "smtp.gmail.com"
GMAIL_SMTP_PORT = 587
GMAIL_SMTP_ENCRYPTION = "STARTTLS"


def _smtp_secrets_path() -> Path:
    return get_settings().storage_dir / ".mf_gmail_smtp_secrets.enc"


def _read_all_smtp_secrets() -> dict[str, dict[str, Any]]:
    path = _smtp_secrets_path()
    if not path.exists():
        return {}
    fernet = _get_or_create_fernet()
    if fernet is None:
        return {}
    try:
        raw = fernet.decrypt(path.read_bytes())
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_all_smtp_secrets(secrets: dict[str, dict[str, Any]]) -> None:
    fernet = _get_or_create_fernet()
    if fernet is None:
        raise RuntimeError("Encrypted backend secret store unavailable.")
    path = _smtp_secrets_path()
    if not secrets:
        path.unlink(missing_ok=True)
        return
    path.write_bytes(fernet.encrypt(json.dumps(secrets).encode("utf-8")))


def normalize_app_password(raw_password: str) -> str:
    """Normalize a 16-character Google App Password (removing spaces pasted from Google UI)."""
    cleaned = re.sub(r"\s+", "", raw_password or "").strip()
    if len(cleaned) != 16:
        raise ValueError(
            "Google App Password must be exactly 16 characters (spaces optional). "
            "Requires Google 2-Step Verification enabled on the account."
        )
    return cleaned


def get_smtp_credentials(account_email: str) -> dict[str, Any] | None:
    email = account_email.strip().lower()
    if email not in APPROVED_GMAIL_ACCOUNTS:
        return None
    return _read_all_smtp_secrets().get(email)


def _sanitize_html(raw_html: str) -> str:
    if not raw_html:
        return ""
    cleaned = re.sub(
        r"<\s*(script|iframe|object|embed|form)[^>]*>.*?<\s*/\s*\1\s*>",
        "",
        raw_html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    cleaned = re.sub(r"\s+on[a-z]+\s*=\s*(['\"]).*?\1", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"javascript\s*:", "", cleaned, flags=re.IGNORECASE)
    return cleaned


def save_gmail_smtp_credentials(
    db: Session,
    account_email: str,
    smtp_username: str,
    app_password: str,
    display_name: str = "",
) -> dict[str, Any]:
    email = account_email.strip().lower()
    if email not in APPROVED_GMAIL_ACCOUNTS:
        raise ValueError(f"'{account_email}' is not an approved Gmail sender account.")

    username = (smtp_username or email).strip().lower()
    if username != email:
        raise ValueError(
            f"SMTP username '{username}' does not match selected sender account '{email}'. "
            "Each Gmail sender account must use its own matching credentials."
        )

    cleaned_pw = normalize_app_password(app_password)
    ensure_approved_gmail_accounts(db)
    acct = db.query(GmailSenderAccount).filter(GmailSenderAccount.account_email == email).first()
    if not acct:
        raise ValueError(f"Sender account record for '{email}' not found.")

    secrets = _read_all_smtp_secrets()
    secrets[email] = {
        "account_email": email,
        "smtp_username": username,
        "app_password": cleaned_pw,
        "smtp_host": GMAIL_SMTP_HOST,
        "smtp_port": GMAIL_SMTP_PORT,
        "smtp_encryption": GMAIL_SMTP_ENCRYPTION,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    _write_all_smtp_secrets(secrets)

    if display_name.strip():
        acct.display_name = display_name.strip()
    acct.auth_method = "smtp"
    acct.smtp_host = GMAIL_SMTP_HOST
    acct.smtp_port = GMAIL_SMTP_PORT
    acct.smtp_username = username
    acct.smtp_encryption = GMAIL_SMTP_ENCRYPTION
    acct.smtp_configured = True
    acct.verified_email = ""
    acct.status = "pending_verification"
    acct.last_error = ""
    db.commit()
    db.refresh(acct)

    return {
        "account_email": email,
        "smtp_username": username,
        "smtp_host": GMAIL_SMTP_HOST,
        "smtp_port": GMAIL_SMTP_PORT,
        "smtp_encryption": GMAIL_SMTP_ENCRYPTION,
        "smtp_configured": True,
        "status": acct.status,
    }


def remove_gmail_smtp_credentials(db: Session, account_email: str) -> dict[str, Any]:
    email = account_email.strip().lower()
    if email not in APPROVED_GMAIL_ACCOUNTS:
        raise ValueError(f"'{account_email}' is not an approved Gmail sender account.")

    secrets = _read_all_smtp_secrets()
    if email in secrets:
        del secrets[email]
        _write_all_smtp_secrets(secrets)

    ensure_approved_gmail_accounts(db)
    acct = db.query(GmailSenderAccount).filter(GmailSenderAccount.account_email == email).first()
    if acct:
        acct.smtp_configured = False
        acct.smtp_username = ""
        has_oauth = bool(get_account_token(email))
        if has_oauth and acct.verified_email.lower() == email:
            acct.auth_method = "oauth"
            acct.status = "connected"
        else:
            acct.verified_email = ""
            acct.status = "not_connected"
        acct.last_error = ""
        db.commit()

    return {
        "account_email": email,
        "smtp_configured": False,
        "status": acct.status if acct else "not_connected",
    }


def test_gmail_smtp_connection(db: Session, account_email: str) -> dict[str, Any]:
    email = account_email.strip().lower()
    if email not in APPROVED_GMAIL_ACCOUNTS:
        raise ValueError(f"'{account_email}' is not an approved Gmail sender account.")

    ensure_approved_gmail_accounts(db)
    acct = db.query(GmailSenderAccount).filter(GmailSenderAccount.account_email == email).first()
    creds = get_smtp_credentials(email)
    if not acct or not creds or not creds.get("app_password"):
        raise ValueError(
            f"Gmail SMTP App Password is not configured for '{email}'. "
            "Configure it in Settings -> Email Configuration -> SMTP Sender Accounts."
        )

    username = str(creds.get("smtp_username") or "").strip().lower()
    if username != email:
        acct.status = "error"
        acct.last_tested_at = datetime.now(timezone.utc)
        acct.last_error = f"SMTP username '{username}' does not match sender '{email}'."
        db.commit()
        raise ValueError(acct.last_error)

    try:
        ctx = ssl.create_default_context()
        with smtplib.SMTP(GMAIL_SMTP_HOST, GMAIL_SMTP_PORT, timeout=15) as server:
            server.ehlo()
            server.starttls(context=ctx)
            server.ehlo()
            server.login(username, str(creds["app_password"]))
        now = datetime.now(timezone.utc)
        acct.auth_method = "smtp"
        acct.status = "connected"
        acct.verified_email = username
        acct.last_connected_at = now
        acct.last_tested_at = now
        acct.last_error = ""
        db.commit()
        return {
            "connected": True,
            "verified": True,
            "account_email": email,
            "verified_email": username,
            "smtp_host": GMAIL_SMTP_HOST,
            "smtp_port": GMAIL_SMTP_PORT,
            "smtp_encryption": GMAIL_SMTP_ENCRYPTION,
            "status": "connected",
            "details": f"Authenticated '{username}' against {GMAIL_SMTP_HOST}:{GMAIL_SMTP_PORT} (STARTTLS).",
        }
    except smtplib.SMTPAuthenticationError as exc:
        err = (
            f"Gmail SMTP authentication failed for '{username}' (code {exc.smtp_code}). "
            "Verify your 16-character Google App Password and ensure 2-Step Verification is enabled."
        )
        acct.status = "error"
        acct.last_tested_at = datetime.now(timezone.utc)
        acct.last_error = err
        db.commit()
        return {"connected": False, "verified": False, "account_email": email, "status": "error", "details": err}
    except Exception as exc:
        err = f"Gmail SMTP connection failed ({type(exc).__name__}): {exc}"
        acct.status = "error"
        acct.last_tested_at = datetime.now(timezone.utc)
        acct.last_error = err
        db.commit()
        return {"connected": False, "verified": False, "account_email": email, "status": "error", "details": err}


def send_email_via_gmail_smtp(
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
    """Send one real email over smtp.gmail.com:587 (STARTTLS) using the selected sender's App Password."""
    email_lower = sender_email.strip().lower()
    if email_lower not in APPROVED_GMAIL_ACCOUNTS:
        return ProviderSendResult(False, "failed", "gmail_smtp", error_message=f"'{sender_email}' is not an approved Gmail sender account.")

    acct = db.query(GmailSenderAccount).filter(GmailSenderAccount.account_email == email_lower).first()
    creds = get_smtp_credentials(email_lower)
    if not acct or not creds or not creds.get("app_password"):
        return ProviderSendResult(
            False,
            "failed",
            "gmail_smtp",
            error_message=f"Gmail SMTP credentials are not configured for '{email_lower}'.",
        )

    username = str(creds.get("smtp_username") or "").strip().lower()
    if username != email_lower:
        return ProviderSendResult(
            False,
            "failed",
            "gmail_smtp",
            error_message=f"SMTP username '{username}' does not match selected sender '{email_lower}'.",
        )

    if acct.status != "connected" or acct.verified_email.lower() != email_lower:
        return ProviderSendResult(
            False,
            "failed",
            "gmail_smtp",
            error_message=f"Gmail SMTP account '{email_lower}' is not verified/connected. Run Test SMTP Connection in Settings first.",
        )

    msg_id = make_msgid(domain="gmail.com")
    msg = EmailMessage()
    msg["Message-ID"] = msg_id
    msg["From"] = f"{sender_name} <{email_lower}>" if sender_name else email_lower
    msg["To"] = to_email
    if cc_emails.strip():
        msg["Cc"] = cc_emails.strip()
    msg["Subject"] = subject
    if headers:
        for k, v in headers.items():
            msg[k] = v

    msg.set_content(body_text or "")
    if body_html:
        msg.add_alternative(_sanitize_html(body_html), subtype="html")

    all_recipients = [to_email]
    for raw_grp in (cc_emails, bcc_emails):
        if raw_grp.strip():
            all_recipients.extend([addr.strip() for addr in raw_grp.split(",") if addr.strip()])

    try:
        ctx = ssl.create_default_context()
        with smtplib.SMTP(GMAIL_SMTP_HOST, GMAIL_SMTP_PORT, timeout=20) as server:
            server.ehlo()
            server.starttls(context=ctx)
            server.ehlo()
            server.login(username, str(creds["app_password"]))
            server.send_message(msg, from_addr=email_lower, to_addrs=all_recipients)
    except smtplib.SMTPAuthenticationError as exc:
        err = f"Gmail SMTP authentication error (code {exc.smtp_code}): verify App Password for '{email_lower}'."
        acct.status = "error"
        acct.last_error = err
        db.commit()
        return ProviderSendResult(False, "failed", "gmail_smtp", error_message=err)
    except smtplib.SMTPRecipientsRefused as exc:
        err = f"SMTP recipient refused for '{to_email}': {exc.recipients}"
        acct.last_error = err
        db.commit()
        return ProviderSendResult(False, "failed", "gmail_smtp", error_message=err)
    except smtplib.SMTPResponseException as exc:
        err = f"Gmail SMTP rejected send (code {exc.smtp_code}): {exc.smtp_error!r}"
        acct.last_error = err
        db.commit()
        return ProviderSendResult(False, "failed", "gmail_smtp", error_message=err)
    except Exception as exc:
        err = f"Gmail SMTP network/send error ({type(exc).__name__}): {exc}"
        acct.last_error = err
        db.commit()
        return ProviderSendResult(False, "failed", "gmail_smtp", error_message=err)

    acct.last_sent_at = datetime.now(timezone.utc)
    acct.last_error = ""
    db.commit()
    return ProviderSendResult(
        success=True,
        delivery_status="accepted_by_smtp",
        provider_name="gmail_smtp",
        provider_message_id=msg_id,
        is_simulated=False,
    )
