from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
import uuid
import httpx
from sqlalchemy.orm import Session

from app.ai.key_manager import _get_or_create_fernet
from app.core.config import get_settings
from app.models.models import CommunicationAuditLog, GmailSenderAccount

APPROVED_GMAIL_ACCOUNTS = [
    "harirk15112003@gmail.com",
]

GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/userinfo.email",
    "openid",
]


def _tokens_file_path() -> Path:
    return get_settings().storage_dir / ".mf_gmail_tokens.enc"


def _read_all_tokens() -> dict[str, dict[str, Any]]:
    path = _tokens_file_path()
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


def _write_all_tokens(tokens: dict[str, dict[str, Any]]) -> None:
    fernet = _get_or_create_fernet()
    if fernet is None:
        raise RuntimeError("Encrypted backend token store unavailable.")
    path = _tokens_file_path()
    if not tokens:
        path.unlink(missing_ok=True)
        return
    path.write_bytes(fernet.encrypt(json.dumps(tokens).encode("utf-8")))


def save_account_token(account_email: str, token_payload: dict[str, Any]) -> None:
    email = account_email.strip().lower()
    if email not in APPROVED_GMAIL_ACCOUNTS:
        raise ValueError(f"Sender account '{account_email}' is not an approved Gmail sender.")
    tokens = _read_all_tokens()
    tokens[email] = token_payload
    _write_all_tokens(tokens)


def get_account_token(account_email: str) -> dict[str, Any] | None:
    email = account_email.strip().lower()
    return _read_all_tokens().get(email)


def delete_account_token(account_email: str) -> None:
    email = account_email.strip().lower()
    tokens = _read_all_tokens()
    if email in tokens:
        tokens.pop(email, None)
        _write_all_tokens(tokens)


def ensure_approved_gmail_accounts(db: Session) -> list[GmailSenderAccount]:
    stale_deleted = (
        db.query(GmailSenderAccount)
        .filter(~GmailSenderAccount.account_email.in_(APPROVED_GMAIL_ACCOUNTS))
        .delete(synchronize_session=False)
    )
    existing = {
        row.account_email.lower(): row
        for row in db.query(GmailSenderAccount).all()
    }
    created = bool(stale_deleted)
    for email in APPROVED_GMAIL_ACCOUNTS:
        if email not in existing:
            row = GmailSenderAccount(
                account_email=email,
                display_name=email.split("@")[0],
                status="not_connected",
            )
            db.add(row)
            existing[email] = row
            created = True
    if created:
        db.commit()
        for row in existing.values():
            db.refresh(row)
    return [existing[e] for e in APPROVED_GMAIL_ACCOUNTS]


def is_oauth_client_configured() -> tuple[bool, str]:
    s = get_settings()
    if not s.google_oauth_client_id or not s.google_oauth_client_secret:
        return (
            False,
            "Missing GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET in backend .env.",
        )
    return True, "Google OAuth 2.0 client credentials configured on backend."


def _sign_oauth_state(account_email: str, workspace_id: int | None = None) -> str:
    fernet = _get_or_create_fernet()
    if fernet is None:
        raise RuntimeError("Encryption store unavailable for OAuth state.")
    payload = {
        "account_email": account_email.lower(),
        "workspace_id": workspace_id,
        "nonce": uuid.uuid4().hex,
        "ts": datetime.now(timezone.utc).timestamp(),
    }
    return fernet.encrypt(json.dumps(payload).encode("utf-8")).decode("utf-8")


def _verify_oauth_state(state_token: str) -> dict[str, Any]:
    fernet = _get_or_create_fernet()
    if fernet is None:
        raise ValueError("Encryption store unavailable.")
    try:
        data = json.loads(fernet.decrypt(state_token.encode("utf-8")).decode("utf-8"))
        # 20-minute OAuth handshake TTL
        if datetime.now(timezone.utc).timestamp() - float(data.get("ts", 0)) > 1200:
            raise ValueError("OAuth session expired. Please click Connect Gmail again.")
        return data
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Invalid or tampered OAuth state parameter.") from exc


def build_gmail_auth_url(account_email: str, workspace_id: int | None = None) -> str:
    email = account_email.strip().lower()
    if email not in APPROVED_GMAIL_ACCOUNTS:
        raise ValueError(f"Account '{account_email}' is not in the approved sender list.")
    ok, msg = is_oauth_client_configured()
    if not ok:
        raise ValueError(msg)

    s = get_settings()
    state = _sign_oauth_state(email, workspace_id)
    params = {
        "client_id": s.google_oauth_client_id,
        "redirect_uri": s.google_oauth_redirect_uri,
        "response_type": "code",
        "scope": " ".join(GMAIL_SCOPES),
        "access_type": "offline",
        "prompt": "consent select_account",
        "login_hint": email,
        "state": state,
    }
    return f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"


def fetch_google_userinfo_email(access_token: str) -> str:
    with httpx.Client(timeout=12.0) as client:
        resp = client.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        resp.raise_for_status()
        data = resp.json()
        return str(data.get("email") or "").strip().lower()


def complete_gmail_oauth_callback(db: Session, code: str, state: str) -> dict[str, Any]:
    state_data = _verify_oauth_state(state)
    expected_email = str(state_data["account_email"]).lower()
    workspace_id = state_data.get("workspace_id")
    ensure_approved_gmail_accounts(db)
    acct = db.query(GmailSenderAccount).filter(GmailSenderAccount.account_email == expected_email).first()
    if not acct:
        raise ValueError(f"Account record for {expected_email} not found.")

    s = get_settings()
    try:
        with httpx.Client(timeout=15.0) as client:
            token_resp = client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": s.google_oauth_client_id,
                    "client_secret": s.google_oauth_client_secret,
                    "redirect_uri": s.google_oauth_redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            token_resp.raise_for_status()
            tok_data = token_resp.json()
    except Exception as exc:
        acct.status = "error"
        acct.last_error = f"OAuth token exchange failed: {type(exc).__name__}"
        db.commit()
        raise ValueError(acct.last_error) from exc

    access_token = str(tok_data.get("access_token") or "")
    refresh_token = str(tok_data.get("refresh_token") or "")
    expires_in = int(tok_data.get("expires_in") or 3600)
    granted_scopes = str(tok_data.get("scope") or "").split()

    if not access_token:
        acct.status = "error"
        acct.last_error = "Google OAuth response did not contain an access token."
        db.commit()
        raise ValueError(acct.last_error)

    try:
        verified_email = fetch_google_userinfo_email(access_token)
    except Exception as exc:
        acct.status = "error"
        acct.last_error = f"Could not verify authenticated Gmail identity: {type(exc).__name__}"
        db.commit()
        raise ValueError(acct.last_error) from exc

    # STRICT IDENTITY CHECK: Never allow one Gmail account's token to bind to the other account
    if verified_email != expected_email:
        acct.status = "error"
        acct.verified_email = verified_email
        acct.last_error = (
            f"Identity mismatch: authorized '{verified_email}', expected '{expected_email}'. "
            "Please sign in with the exact selected Gmail account."
        )
        db.commit()
        raise ValueError(acct.last_error)

    # Preserve existing refresh token if Google omitted refresh_token on re-consent
    prev_tok = get_account_token(expected_email) or {}
    final_refresh = refresh_token or str(prev_tok.get("refresh_token") or "")
    expires_at = (datetime.now(timezone.utc) + timedelta(seconds=max(60, expires_in - 60))).isoformat()

    save_account_token(
        expected_email,
        {
            "account_email": expected_email,
            "access_token": access_token,
            "refresh_token": final_refresh,
            "expires_at": expires_at,
            "scopes": granted_scopes or GMAIL_SCOPES,
        },
    )

    acct.verified_email = verified_email
    acct.status = "connected"
    acct.scopes_json = json.dumps(granted_scopes or GMAIL_SCOPES)
    acct.last_connected_at = datetime.now(timezone.utc)
    acct.last_error = ""
    if workspace_id:
        db.add(
            CommunicationAuditLog(
                workspace_id=int(workspace_id),
                action="gmail_account_connected",
                target_type="gmail_account",
                target_id=expected_email,
                summary=f"Authorized and verified Gmail sender account {expected_email}.",
            )
        )
    db.commit()
    db.refresh(acct)
    return {
        "account_email": acct.account_email,
        "verified_email": acct.verified_email,
        "status": acct.status,
    }


def get_valid_gmail_access_token(db: Session, account_email: str) -> str:
    email = account_email.strip().lower()
    if email not in APPROVED_GMAIL_ACCOUNTS:
        raise ValueError(f"'{account_email}' is not an approved Gmail sender account.")

    acct = db.query(GmailSenderAccount).filter(GmailSenderAccount.account_email == email).first()
    tok = get_account_token(email)
    if not acct or not tok or acct.status == "not_connected":
        raise ValueError(f"Gmail account '{email}' is not connected. Authorize it in Settings -> Email Configuration -> Sender Accounts.")

    if acct.verified_email.lower() != email:
        raise ValueError(f"Gmail identity verification mismatch for '{email}'. Reconnect this account.")

    expires_at_str = str(tok.get("expires_at") or "")
    needs_refresh = True
    if expires_at_str:
        try:
            exp_dt = datetime.fromisoformat(expires_at_str)
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=timezone.utc)
            needs_refresh = datetime.now(timezone.utc) >= exp_dt
        except ValueError:
            needs_refresh = True

    if not needs_refresh and tok.get("access_token"):
        return str(tok["access_token"])

    refresh_token = str(tok.get("refresh_token") or "")
    if not refresh_token:
        acct.status = "token_expired"
        acct.last_error = "OAuth access token expired and no refresh token is stored. Click Reconnect Gmail."
        db.commit()
        raise ValueError(acct.last_error)

    s = get_settings()
    if not s.google_oauth_client_id or not s.google_oauth_client_secret:
        raise ValueError("Missing GOOGLE_OAUTH_CLIENT_ID / GOOGLE_OAUTH_CLIENT_SECRET to refresh expired token.")

    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": s.google_oauth_client_id,
                    "client_secret": s.google_oauth_client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
            )
            if resp.status_code in (400, 401):
                acct.status = "token_expired"
                acct.last_error = "OAuth refresh token expired or revoked. Please click Reconnect Gmail."
                db.commit()
                raise ValueError(acct.last_error)
            resp.raise_for_status()
            ref_data = resp.json()
    except ValueError:
        raise
    except Exception as exc:
        acct.status = "error"
        acct.last_error = f"Failed to refresh OAuth token: {type(exc).__name__}"
        db.commit()
        raise ValueError(acct.last_error) from exc

    new_access = str(ref_data.get("access_token") or "")
    new_exp = int(ref_data.get("expires_in") or 3600)
    tok["access_token"] = new_access
    tok["expires_at"] = (datetime.now(timezone.utc) + timedelta(seconds=max(60, new_exp - 60))).isoformat()
    save_account_token(email, tok)

    acct.status = "connected"
    acct.last_error = ""
    db.commit()
    return new_access


def verify_gmail_account(db: Session, account_email: str) -> dict[str, Any]:
    email = account_email.strip().lower()
    ensure_approved_gmail_accounts(db)
    acct = db.query(GmailSenderAccount).filter(GmailSenderAccount.account_email == email).first()
    if not acct:
        raise ValueError("Approved sender account not found.")

    try:
        token = get_valid_gmail_access_token(db, email)
        verified_email = fetch_google_userinfo_email(token)
        if verified_email != email:
            acct.status = "error"
            acct.last_error = f"Verified identity '{verified_email}' does not match '{email}'."
            db.commit()
            return {"verified": False, "account_email": email, "status": acct.status, "details": acct.last_error}
        acct.verified_email = verified_email
        acct.status = "connected"
        acct.last_error = ""
        db.commit()
        return {
            "verified": True,
            "account_email": email,
            "verified_email": verified_email,
            "status": "connected",
            "details": f"Verified active OAuth token for {verified_email}.",
        }
    except Exception as exc:
        return {"verified": False, "account_email": email, "status": acct.status, "details": str(exc)}


def disconnect_gmail_account(db: Session, account_email: str) -> dict[str, Any]:
    email = account_email.strip().lower()
    ensure_approved_gmail_accounts(db)
    acct = db.query(GmailSenderAccount).filter(GmailSenderAccount.account_email == email).first()
    if not acct:
        raise ValueError("Approved sender account not found.")

    tok = get_account_token(email)
    if tok and (tok.get("refresh_token") or tok.get("access_token")):
        revoke_tok = tok.get("refresh_token") or tok.get("access_token")
        try:
            with httpx.Client(timeout=8.0) as client:
                client.post("https://oauth2.googleapis.com/revoke", params={"token": revoke_tok})
        except Exception:
            pass

    delete_account_token(email)
    acct.status = "not_connected"
    acct.verified_email = ""
    acct.last_error = ""
    acct.scopes_json = "[]"
    db.commit()
    return {"account_email": email, "status": "not_connected", "connected": False, "message": f"Disconnected {email}."}


def serialize_gmail_accounts(db: Session) -> dict[str, Any]:
    accounts = ensure_approved_gmail_accounts(db)
    oauth_ok, oauth_msg = is_oauth_client_configured()
    s = get_settings()
    serialized = []
    for a in accounts:
        has_tok = bool(get_account_token(a.account_email))
        smtp_conn = bool(
            a.smtp_configured
            and a.status == "connected"
            and a.smtp_username.lower() == a.account_email.lower()
        )
        oauth_conn = bool(
            has_tok
            and a.status == "connected"
            and a.verified_email.lower() == a.account_email.lower()
        )
        is_conn = smtp_conn or oauth_conn
        serialized.append(
            {
                "id": a.id,
                "account_email": a.account_email,
                "display_name": a.display_name,
                "verified_email": a.verified_email,
                "status": a.status,
                "auth_method": a.auth_method,
                "smtp_host": a.smtp_host,
                "smtp_port": a.smtp_port,
                "smtp_username": a.smtp_username,
                "smtp_encryption": a.smtp_encryption,
                "smtp_configured": bool(a.smtp_configured),
                "smtp_connected": smtp_conn,
                "oauth_connected": oauth_conn,
                "is_connected": is_conn,
                "connected": is_conn,
                "has_token": has_tok,
                "scopes": json.loads(a.scopes_json or "[]"),
                "last_connected_at": a.last_connected_at.isoformat() if a.last_connected_at else None,
                "last_tested_at": a.last_tested_at.isoformat() if a.last_tested_at else None,
                "last_sent_at": a.last_sent_at.isoformat() if a.last_sent_at else None,
                "last_error": a.last_error,
            }
        )
    return {
        "oauth_client_configured": oauth_ok,
        "oauth_configured": oauth_ok,
        "oauth_configuration_message": oauth_msg,
        "redirect_uri": s.google_oauth_redirect_uri,
        "required_scopes": GMAIL_SCOPES,
        "approved_accounts": APPROVED_GMAIL_ACCOUNTS,
        "accounts": serialized,
    }
