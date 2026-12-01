from __future__ import annotations

import os
from pathlib import Path
from functools import lru_cache


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_STORAGE_DIR = PROJECT_ROOT / "storage"


def _load_env_file(env_path: Path) -> None:
    """Load simple KEY=VALUE lines from .env if present and not already set."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


_load_env_file(PROJECT_ROOT / ".env")


class Settings:
    """Application configuration loaded from environment variables."""

    def __init__(self) -> None:
        self.app_name: str = os.getenv("APP_NAME", "MarketingFlow AI")
        self.app_env: str = os.getenv("APP_ENV", "development")
        self.log_level: str = os.getenv("LOG_LEVEL", "INFO")

        raw_storage = os.getenv("STORAGE_DIR", str(DEFAULT_STORAGE_DIR))
        storage_path = Path(raw_storage)
        if not storage_path.is_absolute():
            storage_path = (PROJECT_ROOT / storage_path).resolve()
        self.storage_dir: Path = storage_path
        self.uploads_dir: Path = self.storage_dir / "uploads"
        self.cleaned_dir: Path = self.storage_dir / "cleaned"
        self.reports_dir: Path = self.storage_dir / "reports"
        self.creatives_dir: Path = self.storage_dir / "marketing_creatives"
        self.sample_data_dir: Path = PROJECT_ROOT / "sample_data"

        default_db = f"sqlite:///{(self.storage_dir / 'marketingflow.db').as_posix()}"
        self.database_url: str = os.getenv("DATABASE_URL", default_db)

        self.max_upload_size_mb: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "50"))
        self.max_upload_size_bytes: int = self.max_upload_size_mb * 1024 * 1024

        cors_raw = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173",
        )
        self.cors_origins: list[str] = [o.strip() for o in cors_raw.split(",") if o.strip()]

        self.ai_provider: str = os.getenv("AI_PROVIDER", "none").lower()
        self.ai_api_key: str = os.getenv("AI_API_KEY", "")
        self.ai_model: str = os.getenv("AI_MODEL", "")
        self.ai_base_url: str = os.getenv("AI_BASE_URL", "")
        self.ai_allow_pii: bool = os.getenv("AI_ALLOW_PII", "false").lower() == "true"
        self.ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
        self.ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.2:latest")
        self.ai_fallback_ollama: bool = os.getenv("AI_FALLBACK_OLLAMA", "true").lower() == "true"

        # Cloudflare Workers AI (Image Generation)
        self.cloudflare_api_token: str = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
        self.cloudflare_account_id: str = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()

        # Personalized Communication Providers (Secrets stay strictly on backend)
        self.public_base_url: str = os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
        self.email_provider: str = os.getenv("EMAIL_PROVIDER", "simulation").lower()
        self.email_sender_name: str = os.getenv("EMAIL_SENDER_NAME", "MarketingFlow Team")
        self.email_sender_address: str = os.getenv("EMAIL_SENDER_ADDRESS", "")
        self.email_api_key: str = os.getenv("EMAIL_API_KEY", "")
        self.resend_api_key: str = os.getenv("RESEND_API_KEY", "")
        self.sendgrid_api_key: str = os.getenv("SENDGRID_API_KEY", "")
        self.ses_region: str = os.getenv("AWS_SES_REGION", "")
        self.smtp_host: str = os.getenv("SMTP_HOST", "")
        self.smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_user: str = os.getenv("SMTP_USER", "")
        self.smtp_password: str = os.getenv("SMTP_PASSWORD", "")
        self.smtp_use_tls: bool = os.getenv("SMTP_USE_TLS", "true").lower() == "true"
        self.email_webhook_secret: str = os.getenv("EMAIL_WEBHOOK_SECRET", "")

        self.sms_provider: str = os.getenv("SMS_PROVIDER", "simulation").lower()
        self.twilio_account_sid: str = os.getenv("TWILIO_ACCOUNT_SID", "")
        self.twilio_auth_token: str = os.getenv("TWILIO_AUTH_TOKEN", "")
        self.twilio_from_number: str = os.getenv("TWILIO_FROM_NUMBER", "")
        self.sms_api_key: str = os.getenv("SMS_API_KEY", "")
        self.sms_api_url: str = os.getenv("SMS_API_URL", "")
        self.sms_sender_id: str = os.getenv("SMS_SENDER_ID", "")
        self.sms_dlt_entity_id: str = os.getenv("SMS_DLT_ENTITY_ID", "")

        self.whatsapp_provider: str = os.getenv("WHATSAPP_PROVIDER", "unconfigured").lower()
        self.whatsapp_access_token: str = os.getenv("WHATSAPP_ACCESS_TOKEN", "")
        self.whatsapp_phone_number_id: str = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
        self.whatsapp_business_account_id: str = os.getenv("WHATSAPP_BUSINESS_ACCOUNT_ID", "")
        self.whatsapp_verify_token: str = os.getenv("WHATSAPP_VERIFY_TOKEN", "")

        self.comm_frequency_cap_days: int = int(os.getenv("COMM_FREQUENCY_CAP_DAYS", "7"))
        self.comm_frequency_cap_max: int = int(os.getenv("COMM_FREQUENCY_CAP_MAX", "3"))

        # Google OAuth 2.0 for Approved Gmail Sender Accounts
        self.frontend_base_url: str = os.getenv("FRONTEND_BASE_URL", "http://127.0.0.1:5173").rstrip("/")
        self.google_oauth_client_id: str = os.getenv("GOOGLE_OAUTH_CLIENT_ID", "").strip()
        self.google_oauth_client_secret: str = os.getenv("GOOGLE_OAUTH_CLIENT_SECRET", "").strip()
        self.google_oauth_redirect_uri: str = os.getenv(
            "GOOGLE_OAUTH_REDIRECT_URI",
            f"{self.public_base_url}/api/communication/gmail/callback",
        ).strip()

    def ensure_directories(self) -> None:
        for path in (
            self.storage_dir,
            self.uploads_dir,
            self.cleaned_dir,
            self.reports_dir,
            self.creatives_dir,
            self.sample_data_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
