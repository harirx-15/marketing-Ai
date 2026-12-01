from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Any
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


def _master_key_path() -> Path:
    return get_settings().storage_dir / ".mf_master.key"


def _secrets_file_path() -> Path:
    return get_settings().storage_dir / ".mf_ai_secrets.enc"


def _meta_file_path() -> Path:
    return get_settings().storage_dir / ".mf_ai_meta.json"


def _get_or_create_fernet() -> Fernet | None:
    env_master = os.getenv("MF_SECRET_MASTER_KEY", "").strip()
    try:
        if env_master:
            return Fernet(env_master.encode("utf-8"))
        key_path = _master_key_path()
        if not key_path.exists():
            key = Fernet.generate_key()
            key_path.write_bytes(key)
        else:
            key = key_path.read_bytes().strip()
        return Fernet(key)
    except Exception:
        return None


def mask_api_key(api_key: str) -> str:
    clean = (api_key or "").strip()
    if not clean:
        return ""
    if len(clean) <= 8:
        return "•" * len(clean)
    return f"{clean[:4]}{'•' * max(6, len(clean) - 8)}{clean[-4:]}"


def save_encrypted_api_key(provider: str, api_key: str) -> dict[str, Any]:
    clean_key = (api_key or "").strip()
    if not clean_key:
        raise ValueError("API key cannot be empty.")

    fernet = _get_or_create_fernet()
    if fernet is None:
        raise RuntimeError(
            "Encrypted backend secret store could not be initialized. Set AI_API_KEY in backend .env instead."
        )

    existing = _read_all_secrets(fernet)
    existing[provider.lower()] = clean_key
    token = fernet.encrypt(json.dumps(existing).encode("utf-8"))
    _secrets_file_path().write_bytes(token)
    return {
        "saved": True,
        "masked_key": mask_api_key(clean_key),
        "storage_mode": "encrypted_local_store",
    }


def clear_encrypted_api_key(provider: str | None = None) -> None:
    sec_path = _secrets_file_path()
    if not sec_path.exists():
        return
    if provider is None:
        sec_path.unlink(missing_ok=True)
        return
    fernet = _get_or_create_fernet()
    if fernet is None:
        sec_path.unlink(missing_ok=True)
        return
    existing = _read_all_secrets(fernet)
    existing.pop(provider.lower(), None)
    if existing:
        sec_path.write_bytes(fernet.encrypt(json.dumps(existing).encode("utf-8")))
    else:
        sec_path.unlink(missing_ok=True)


def _read_all_secrets(fernet: Fernet) -> dict[str, str]:
    sec_path = _secrets_file_path()
    if not sec_path.exists():
        return {}
    try:
        raw = fernet.decrypt(sec_path.read_bytes())
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else {}
    except (InvalidToken, Exception):
        return {}


def get_effective_api_key(provider: str) -> tuple[str, str]:
    """Return (api_key, source) without ever logging or returning key to frontend."""
    prov = (provider or "none").lower()
    if prov == "none":
        return "", "none"

    fernet = _get_or_create_fernet()
    if fernet is not None:
        secrets = _read_all_secrets(fernet)
        if secrets.get(prov):
            return secrets[prov].strip(), "encrypted_local_store"
        # Allow shared 'google_ai_studio' / 'gemini' alias
        if prov in ("gemini", "google_ai_studio"):
            alt = secrets.get("google_ai_studio") or secrets.get("gemini")
            if alt:
                return alt.strip(), "encrypted_local_store"

    # Environment variable fallback
    settings = get_settings()
    if prov == "cloudflare":
        env_cf = settings.cloudflare_api_token or os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
        if env_cf:
            return env_cf, "env"
        return "", "none"

    if settings.ai_api_key:
        return settings.ai_api_key.strip(), "env"
    if prov in ("gemini", "google_ai_studio"):
        env_g = os.getenv("GOOGLE_AI_API_KEY", "").strip() or os.getenv("GEMINI_API_KEY", "").strip()
        if env_g:
            return env_g, "env"

    return "", "none"


def record_connection_check(status: str, message: str, model: str = "") -> dict[str, Any]:
    meta = {
        "last_checked_at": datetime.now(timezone.utc).isoformat(),
        "last_check_status": status,  # connected, error, untested
        "last_error_message": message if status != "connected" else "",
        "last_checked_message": message,
        "last_checked_model": model,
    }
    _meta_file_path().write_text(json.dumps(meta), encoding="utf-8")
    return meta


def get_connection_check_meta() -> dict[str, Any]:
    p = _meta_file_path()
    if not p.exists():
        return {
            "last_checked_at": None,
            "last_check_status": "untested",
            "last_error_message": "",
            "last_checked_message": "Connection has not been tested yet.",
        }
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {
            "last_checked_at": None,
            "last_check_status": "untested",
            "last_error_message": "",
            "last_checked_message": "",
        }
