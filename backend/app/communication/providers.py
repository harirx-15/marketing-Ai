from __future__ import annotations

from email.message import EmailMessage
import smtplib
import time
from typing import Any
import uuid
import httpx

from app.core.config import get_settings


class ProviderSendResult:
    def __init__(
        self,
        success: bool,
        delivery_status: str,
        provider_name: str,
        provider_message_id: str = "",
        error_message: str = "",
        is_simulated: bool = False,
    ) -> None:
        self.success = success
        self.delivery_status = delivery_status
        self.provider_name = provider_name
        self.provider_message_id = provider_message_id
        self.error_message = error_message
        self.is_simulated = is_simulated

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "delivery_status": self.delivery_status,
            "provider_name": self.provider_name,
            "provider_message_id": self.provider_message_id,
            "error_message": self.error_message,
            "is_simulated": self.is_simulated,
        }


# ==============================================================================
# EMAIL PROVIDERS
# ==============================================================================

class BaseEmailProvider:
    name: str = "base"

    def is_configured(self) -> tuple[bool, str]:
        raise NotImplementedError

    def test_connection(self) -> dict[str, Any]:
        ok, reason = self.is_configured()
        return {"connected": ok, "provider": self.name, "details": reason}

    def send_email(
        self,
        sender_name: str,
        sender_email: str,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: str,
        headers: dict[str, str] | None = None,
    ) -> ProviderSendResult:
        raise NotImplementedError


class SimulationEmailProvider(BaseEmailProvider):
    name = "simulation"

    def is_configured(self) -> tuple[bool, str]:
        return True, "Preview & simulation mode active. No real external emails are dispatched."

    def send_email(
        self,
        sender_name: str,
        sender_email: str,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: str,
        headers: dict[str, str] | None = None,
    ) -> ProviderSendResult:
        return ProviderSendResult(
            success=True,
            delivery_status="simulated",
            provider_name="simulation",
            provider_message_id=f"sim-{uuid.uuid4().hex[:12]}",
            is_simulated=True,
        )


class SMTPProvider(BaseEmailProvider):
    name = "smtp"

    def is_configured(self) -> tuple[bool, str]:
        s = get_settings()
        if not s.smtp_host:
            return False, "Missing SMTP_HOST in backend environment variables."
        if not (s.email_sender_address or s.smtp_user):
            return False, "Missing EMAIL_SENDER_ADDRESS or SMTP_USER."
        return True, f"SMTP configured ({s.smtp_host}:{s.smtp_port})."

    def test_connection(self) -> dict[str, Any]:
        ok, reason = self.is_configured()
        if not ok:
            return {"connected": False, "provider": self.name, "details": reason}
        s = get_settings()
        try:
            with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as server:
                if s.smtp_use_tls:
                    server.starttls()
                if s.smtp_user and s.smtp_password:
                    server.login(s.smtp_user, s.smtp_password)
                server.noop()
            return {"connected": True, "provider": self.name, "details": f"Authenticated to {s.smtp_host}:{s.smtp_port}."}
        except Exception as exc:
            return {"connected": False, "provider": self.name, "details": f"SMTP connection failed: {type(exc).__name__}: {exc}"}

    def send_email(
        self,
        sender_name: str,
        sender_email: str,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: str,
        headers: dict[str, str] | None = None,
    ) -> ProviderSendResult:
        ok, reason = self.is_configured()
        if not ok:
            return ProviderSendResult(False, "failed", self.name, error_message=reason)
        s = get_settings()
        from_addr = sender_email or s.email_sender_address or s.smtp_user
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f"{sender_name} <{from_addr}>" if sender_name else from_addr
        msg["To"] = to_email
        if headers:
            for hk, hv in headers.items():
                msg[hk] = hv
        msg.set_content(body_text)
        if body_html:
            msg.add_alternative(body_html, subtype="html")
        try:
            with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as server:
                if s.smtp_use_tls:
                    server.starttls()
                if s.smtp_user and s.smtp_password:
                    server.login(s.smtp_user, s.smtp_password)
                server.send_message(msg)
            return ProviderSendResult(
                success=True,
                delivery_status="accepted_by_provider",
                provider_name=self.name,
                provider_message_id=msg.get("Message-ID") or f"smtp-{uuid.uuid4().hex[:10]}",
            )
        except Exception as exc:
            return ProviderSendResult(False, "failed", self.name, error_message=f"{type(exc).__name__}: {exc}")


class ResendProvider(BaseEmailProvider):
    name = "resend"

    def _key(self) -> str:
        s = get_settings()
        return (s.resend_api_key or s.email_api_key).strip()

    def is_configured(self) -> tuple[bool, str]:
        s = get_settings()
        if not self._key():
            return False, "Missing RESEND_API_KEY (or EMAIL_API_KEY) in backend environment."
        if not s.email_sender_address:
            return False, "Missing EMAIL_SENDER_ADDRESS for verified Resend sender."
        return True, "Resend API key and sender configured."

    def send_email(
        self,
        sender_name: str,
        sender_email: str,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: str,
        headers: dict[str, str] | None = None,
    ) -> ProviderSendResult:
        ok, reason = self.is_configured()
        if not ok:
            return ProviderSendResult(False, "failed", self.name, error_message=reason)
        s = get_settings()
        from_addr = sender_email or s.email_sender_address
        from_header = f"{sender_name} <{from_addr}>" if sender_name else from_addr
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {self._key()}", "Content-Type": "application/json"},
                    json={
                        "from": from_header,
                        "to": [to_email],
                        "subject": subject,
                        "text": body_text,
                        "html": body_html,
                        **({"headers": headers} if headers else {}),
                    },
                )
                resp.raise_for_status()
                msg_id = str(resp.json().get("id", ""))
            return ProviderSendResult(True, "accepted_by_provider", self.name, provider_message_id=msg_id)
        except Exception as exc:
            return ProviderSendResult(False, "failed", self.name, error_message=f"{type(exc).__name__}: {exc}")


class SendGridProvider(BaseEmailProvider):
    name = "sendgrid"

    def _key(self) -> str:
        s = get_settings()
        return (s.sendgrid_api_key or s.email_api_key).strip()

    def is_configured(self) -> tuple[bool, str]:
        s = get_settings()
        if not self._key():
            return False, "Missing SENDGRID_API_KEY (or EMAIL_API_KEY) in backend environment."
        if not s.email_sender_address:
            return False, "Missing EMAIL_SENDER_ADDRESS for SendGrid sender."
        return True, "SendGrid API key configured."

    def send_email(
        self,
        sender_name: str,
        sender_email: str,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: str,
        headers: dict[str, str] | None = None,
    ) -> ProviderSendResult:
        ok, reason = self.is_configured()
        if not ok:
            return ProviderSendResult(False, "failed", self.name, error_message=reason)
        s = get_settings()
        from_addr = sender_email or s.email_sender_address
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(
                    "https://api.sendgrid.com/v3/mail/send",
                    headers={"Authorization": f"Bearer {self._key()}", "Content-Type": "application/json"},
                    json={
                        "personalizations": [{"to": [{"email": to_email}]}],
                        "from": {"email": from_addr, "name": sender_name or from_addr},
                        "subject": subject,
                        "content": [
                            {"type": "text/plain", "value": body_text},
                            {"type": "text/html", "value": body_html or body_text},
                        ],
                        **({"headers": headers} if headers else {}),
                    },
                )
                resp.raise_for_status()
                msg_id = resp.headers.get("X-Message-Id", f"sg-{uuid.uuid4().hex[:10]}")
            return ProviderSendResult(True, "accepted_by_provider", self.name, provider_message_id=msg_id)
        except Exception as exc:
            return ProviderSendResult(False, "failed", self.name, error_message=f"{type(exc).__name__}: {exc}")


class SESProvider(BaseEmailProvider):
    name = "ses"

    def is_configured(self) -> tuple[bool, str]:
        s = get_settings()
        if not s.ses_region or not s.email_sender_address:
            return False, "Amazon SES requires AWS_SES_REGION, AWS credentials in env, and EMAIL_SENDER_ADDRESS."
        try:
            import boto3  # type: ignore  # noqa: F401
        except ImportError:
            return False, "Amazon SES adapter requires 'boto3' installed and AWS credentials configured."
        return True, f"Amazon SES configured in {s.ses_region}."

    def send_email(self, sender_name: str, sender_email: str, to_email: str, subject: str, body_text: str, body_html: str, headers: dict[str, str] | None = None) -> ProviderSendResult:
        ok, reason = self.is_configured()
        if not ok:
            return ProviderSendResult(False, "failed", self.name, error_message=reason)
        import boto3  # type: ignore
        s = get_settings()
        from_addr = sender_email or s.email_sender_address
        try:
            client = boto3.client("ses", region_name=s.ses_region)
            resp = client.send_email(
                Source=f"{sender_name} <{from_addr}>" if sender_name else from_addr,
                Destination={"ToAddresses": [to_email]},
                Message={
                    "Subject": {"Data": subject, "Charset": "UTF-8"},
                    "Body": {
                        "Text": {"Data": body_text, "Charset": "UTF-8"},
                        "Html": {"Data": body_html or body_text, "Charset": "UTF-8"},
                    },
                },
            )
            return ProviderSendResult(True, "accepted_by_provider", self.name, provider_message_id=str(resp.get("MessageId", "")))
        except Exception as exc:
            return ProviderSendResult(False, "failed", self.name, error_message=f"{type(exc).__name__}: {exc}")


EMAIL_PROVIDERS: dict[str, BaseEmailProvider] = {
    "simulation": SimulationEmailProvider(),
    "smtp": SMTPProvider(),
    "resend": ResendProvider(),
    "sendgrid": SendGridProvider(),
    "ses": SESProvider(),
}


def get_email_provider(provider_name: str | None = None) -> BaseEmailProvider:
    s = get_settings()
    name = (provider_name or s.email_provider or "simulation").lower()
    return EMAIL_PROVIDERS.get(name, EMAIL_PROVIDERS["simulation"])


# ==============================================================================
# SMS PROVIDERS
# ==============================================================================

def get_sms_provider_status(provider_name: str | None = None, dlt_entity_id: str = "", dlt_header_id: str = "") -> dict[str, Any]:
    s = get_settings()
    name = (provider_name or s.sms_provider or "simulation").lower()
    if name == "simulation":
        return {"provider": "simulation", "configured": True, "is_simulated": True, "details": "SMS simulation/preview mode active. No real SMS sent."}
    if name == "twilio":
        ok = bool(s.twilio_account_sid and s.twilio_auth_token and s.twilio_from_number)
        return {
            "provider": "twilio",
            "configured": ok,
            "is_simulated": False,
            "details": "Twilio SMS credentials configured." if ok else "Missing TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, or TWILIO_FROM_NUMBER.",
        }
    if name == "india_dlt_sms":
        ent = dlt_entity_id or s.sms_dlt_entity_id
        hdr = dlt_header_id or s.sms_sender_id
        ok = bool(s.sms_api_key and s.sms_api_url and ent and hdr)
        return {
            "provider": "india_dlt_sms",
            "configured": ok,
            "is_simulated": False,
            "details": (
                "India DLT SMS gateway configured (requires per-campaign approved DLT Template ID)."
                if ok
                else "India TRAI/DLT SMS requires SMS_API_KEY, SMS_API_URL, SMS_SENDER_ID (DLT Header), and SMS_DLT_ENTITY_ID."
            ),
        }
    return {"provider": name, "configured": False, "is_simulated": False, "details": "Unknown SMS provider."}


def send_sms_via_provider(
    provider_name: str,
    to_phone: str,
    body_text: str,
    dlt_template_id: str = "",
    dlt_entity_id: str = "",
    sender_id: str = "",
    message_category: str = "promotional",
) -> ProviderSendResult:
    s = get_settings()
    name = (provider_name or s.sms_provider or "simulation").lower()

    if name == "simulation":
        return ProviderSendResult(True, "simulated", "simulation", f"sms-sim-{uuid.uuid4().hex[:10]}", is_simulated=True)

    if name == "twilio":
        if not (s.twilio_account_sid and s.twilio_auth_token and s.twilio_from_number):
            return ProviderSendResult(False, "failed", "twilio", error_message="Twilio credentials missing in backend env.")
        try:
            url = f"https://api.twilio.com/2010-04-01/Accounts/{s.twilio_account_sid}/Messages.json"
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(
                    url,
                    auth=(s.twilio_account_sid, s.twilio_auth_token),
                    data={"From": s.twilio_from_number, "To": to_phone, "Body": body_text},
                )
                resp.raise_for_status()
                sid = str(resp.json().get("sid", ""))
            return ProviderSendResult(True, "accepted_by_provider", "twilio", provider_message_id=sid)
        except Exception as exc:
            return ProviderSendResult(False, "failed", "twilio", error_message=f"{type(exc).__name__}: {exc}")

    if name == "india_dlt_sms":
        ent = dlt_entity_id or s.sms_dlt_entity_id
        hdr = sender_id or s.sms_sender_id
        if not (s.sms_api_key and s.sms_api_url and ent and hdr):
            return ProviderSendResult(False, "failed", "india_dlt_sms", error_message="India DLT gateway env configuration incomplete.")
        if message_category == "promotional" and not dlt_template_id.strip():
            return ProviderSendResult(False, "failed", "india_dlt_sms", error_message="TRAI/DLT compliance: Approved DLT Template ID is required.")
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(
                    s.sms_api_url,
                    headers={"authkey": s.sms_api_key, "Content-Type": "application/json"},
                    json={
                        "sender": hdr,
                        "dlt_entity_id": ent,
                        "dlt_template_id": dlt_template_id,
                        "mobiles": to_phone,
                        "message": body_text,
                    },
                )
                resp.raise_for_status()
                msg_id = str(resp.json().get("request_id", f"dlt-{uuid.uuid4().hex[:10]}"))
            return ProviderSendResult(True, "accepted_by_provider", "india_dlt_sms", provider_message_id=msg_id)
        except Exception as exc:
            return ProviderSendResult(False, "failed", "india_dlt_sms", error_message=f"{type(exc).__name__}: {exc}")

    return ProviderSendResult(False, "failed", name, error_message=f"Unsupported SMS provider '{name}'.")


# ==============================================================================
# WHATSAPP BUSINESS PLATFORM (OFFICIAL CLOUD API ONLY)
# ==============================================================================

def get_whatsapp_provider_status(phone_number_id_override: str = "") -> dict[str, Any]:
    s = get_settings()
    pid = phone_number_id_override or s.whatsapp_phone_number_id
    configured = bool(s.whatsapp_provider == "whatsapp_cloud" and s.whatsapp_access_token and pid)
    return {
        "provider": s.whatsapp_provider if configured else "unconfigured",
        "configured": configured,
        "status": "configured" if configured else "configuration_required",
        "details": (
            f"Official WhatsApp Cloud API configured (Phone ID: {pid})."
            if configured
            else "WhatsApp Business Platform is not configured. Set WHATSAPP_PROVIDER=whatsapp_cloud, WHATSAPP_ACCESS_TOKEN, and WHATSAPP_PHONE_NUMBER_ID in backend .env."
        ),
    }


def send_whatsapp_template_via_cloud_api(
    to_phone: str,
    template_name: str,
    variables: list[str],
    phone_number_id_override: str = "",
    language_code: str = "en",
) -> ProviderSendResult:
    s = get_settings()
    pid = phone_number_id_override or s.whatsapp_phone_number_id
    if s.whatsapp_provider != "whatsapp_cloud" or not s.whatsapp_access_token or not pid:
        return ProviderSendResult(
            False,
            "failed",
            "unconfigured",
            error_message="Official WhatsApp Cloud API credentials are not configured.",
        )
    if not template_name.strip():
        return ProviderSendResult(
            False,
            "failed",
            "whatsapp_cloud",
            error_message="An approved WhatsApp template name is required.",
        )
    url = f"https://graph.facebook.com/v20.0/{pid}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone.lstrip("+"),
        "type": "template",
        "template": {
            "name": template_name.strip(),
            "language": {"code": language_code},
            "components": [
                {
                    "type": "body",
                    "parameters": [{"type": "text", "text": v} for v in variables],
                }
            ]
            if variables
            else [],
        },
    }
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                url,
                headers={"Authorization": f"Bearer {s.whatsapp_access_token}", "Content-Type": "application/json"},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            msg_id = str((data.get("messages") or [{}])[0].get("id", ""))
        return ProviderSendResult(True, "accepted_by_provider", "whatsapp_cloud", provider_message_id=msg_id)
    except Exception as exc:
        return ProviderSendResult(False, "failed", "whatsapp_cloud", error_message=f"{type(exc).__name__}: {exc}")


def respect_rate_limit(sent_count: int, rate_limit_per_minute: int) -> None:
    if rate_limit_per_minute > 0 and sent_count > 0 and sent_count % rate_limit_per_minute == 0:
        time.sleep(0.05)  # lightweight pacing hook; full async queueing handles production bursts
