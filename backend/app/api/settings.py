from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.cloudflare_ai import (
    CLOUDFLARE_DASHBOARD_URL,
    CLOUDFLARE_IMAGE_MODELS,
    DEFAULT_CLOUDFLARE_IMAGE_MODEL,
    discover_cloudflare_account_id,
    get_effective_cloudflare_credentials,
    save_cloudflare_account_id,
    verify_cloudflare_credentials,
)
from app.ai.error_handler import GOOGLE_AI_STUDIO_KEY_URL
from app.ai.google_ai_studio import DEFAULT_GOOGLE_MODEL, SUPPORTED_GOOGLE_MODELS, list_google_ai_models
from app.ai.key_manager import (
    clear_encrypted_api_key,
    get_connection_check_meta,
    get_effective_api_key,
    mask_api_key,
    record_connection_check,
    save_encrypted_api_key,
)
from app.ai.ollama_provider import list_ollama_models
from app.ai.provider import test_provider_connection
from app.core.config import get_settings
from app.database.session import get_db
from app.models.models import AppSetting
from app.schemas.schemas import AISettingsUpdate

router = APIRouter(prefix="/api/settings", tags=["Settings"])

SETTING_KEYS = ("ai_provider", "ai_model", "ai_base_url", "ai_allow_pii")


class AITestRequest(BaseModel):
    ai_provider: str = Field(default="google_ai_studio")
    ai_api_key: str | None = None
    ai_model: str = Field(default=DEFAULT_GOOGLE_MODEL)
    ai_base_url: str = Field(default="")


def get_effective_ai_config(db: Session) -> dict[str, Any]:
    settings = get_settings()
    rows = {
        row.key: row.value
        for row in db.query(AppSetting).filter(AppSetting.key.in_(SETTING_KEYS)).all()
    }
    # Clean up any legacy plaintext key rows if present
    legacy = db.query(AppSetting).filter(AppSetting.key == "ai_api_key_override").first()
    if legacy:
        db.delete(legacy)
        db.commit()

    provider = (rows.get("ai_provider") or settings.ai_provider or "none").lower()
    if provider == "gemini":
        provider = "google_ai_studio"
    model = rows.get("ai_model") or settings.ai_model or (DEFAULT_GOOGLE_MODEL if provider == "google_ai_studio" else "")
    base_url = rows.get("ai_base_url") or settings.ai_base_url or ""
    allow_pii = rows.get("ai_allow_pii", str(settings.ai_allow_pii)).lower() == "true"

    api_key, key_source = get_effective_api_key(provider)
    check_meta = get_connection_check_meta()

    return {
        "ai_provider": provider,
        "ai_model": model,
        "ai_base_url": base_url,
        "ai_allow_pii": allow_pii,
        "api_key_configured": bool(api_key),
        "api_key_source": key_source,
        "masked_key": mask_api_key(api_key),
        "storage_mode": "encrypted_local_store" if key_source == "encrypted_local_store" else key_source,
        "google_ai_studio_url": GOOGLE_AI_STUDIO_KEY_URL,
        **check_meta,
        "_api_key": api_key,
    }


@router.get("/ai")
def read_ai_settings(db: Session = Depends(get_db)) -> dict[str, Any]:
    cfg = get_effective_ai_config(db)
    cfg.pop("_api_key", None)
    return cfg


@router.put("/ai")
def update_ai_settings(payload: AISettingsUpdate, db: Session = Depends(get_db)) -> dict[str, Any]:
    prov = payload.ai_provider.strip().lower()
    if prov == "gemini":
        prov = "google_ai_studio"

    updates = {
        "ai_provider": prov,
        "ai_model": payload.ai_model.strip(),
        "ai_base_url": payload.ai_base_url.strip(),
        "ai_allow_pii": "true" if payload.ai_allow_pii else "false",
    }
    for key, val in updates.items():
        row = db.query(AppSetting).filter(AppSetting.key == key).first()
        if row:
            row.value = val
        else:
            db.add(AppSetting(key=key, value=val))
    db.commit()

    if payload.ai_api_key is not None and payload.ai_api_key.strip():
        try:
            save_encrypted_api_key(prov, payload.ai_api_key.strip())
            record_connection_check("untested", "New API key saved in encrypted backend store. Click Test Connection to verify.", payload.ai_model.strip())
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    cfg = get_effective_ai_config(db)
    cfg.pop("_api_key", None)
    return cfg


@router.post("/ai/test")
def test_ai_settings_connection(payload: AITestRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    prov = payload.ai_provider.strip().lower()
    if prov == "gemini":
        prov = "google_ai_studio"
    key = (payload.ai_api_key or "").strip()
    if not key:
        key, _ = get_effective_api_key(prov)
    res = test_provider_connection(prov, key, payload.ai_model.strip(), payload.ai_base_url.strip())
    record_connection_check(
        status="connected" if res.get("connected") else "error",
        message=res.get("details") or res.get("message") or "",
        model=payload.ai_model.strip(),
    )
    return res


@router.post("/ai/clear")
def clear_ai_api_key(provider: str = "google_ai_studio", db: Session = Depends(get_db)) -> dict[str, Any]:
    prov = provider.strip().lower()
    if prov == "gemini":
        prov = "google_ai_studio"
    clear_encrypted_api_key(prov)
    record_connection_check("untested", "Stored API key cleared from encrypted backend store.")
    cfg = get_effective_ai_config(db)
    cfg.pop("_api_key", None)
    return cfg


@router.get("/ai/models")
def get_supported_ai_models(provider: str = "google_ai_studio") -> dict[str, Any]:
    prov = provider.strip().lower()
    if prov in ("gemini", "google_ai_studio"):
        key, _ = get_effective_api_key("google_ai_studio")
        return {"provider": "google_ai_studio", "models": list_google_ai_models(key) or SUPPORTED_GOOGLE_MODELS}
    if prov == "ollama":
        return {"provider": "ollama", "models": list_ollama_models()}
    if prov == "openai":
        return {"provider": "openai", "models": [{"id": "gpt-4o-mini", "label": "GPT-4o Mini"}, {"id": "gpt-4o", "label": "GPT-4o"}]}
    if prov == "anthropic":
        return {"provider": "anthropic", "models": [{"id": "claude-3-5-haiku-latest", "label": "Claude 3.5 Haiku"}]}
    return {"provider": prov, "models": []}


# ==============================================================================
# CLOUDFLARE WORKERS AI (IMAGE GENERATION) SETTINGS
# ==============================================================================

class CloudflareImageSettingsUpdate(BaseModel):
    cloudflare_api_token: str | None = None
    cloudflare_account_id: str | None = None
    default_image_model: str = Field(default=DEFAULT_CLOUDFLARE_IMAGE_MODEL)


class CloudflareImageTestRequest(BaseModel):
    cloudflare_api_token: str | None = None
    cloudflare_account_id: str | None = None


def _get_effective_cloudflare_config(db: Session) -> dict[str, Any]:
    token, account_id, source = get_effective_cloudflare_credentials(db)
    model_row = db.query(AppSetting).filter(AppSetting.key == "cloudflare_image_model").first()
    model = (model_row.value if model_row and model_row.value else DEFAULT_CLOUDFLARE_IMAGE_MODEL).strip()
    return {
        "provider": "cloudflare",
        "token_configured": bool(token),
        "token_source": source,
        "masked_token": mask_api_key(token),
        "masked_account_id": mask_api_key(account_id),
        "account_id_configured": bool(account_id),
        "default_image_model": model,
        "models": CLOUDFLARE_IMAGE_MODELS,
        "cloudflare_dashboard_url": CLOUDFLARE_DASHBOARD_URL,
    }


@router.get("/image-ai")
def read_image_ai_settings(db: Session = Depends(get_db)) -> dict[str, Any]:
    return _get_effective_cloudflare_config(db)


@router.put("/image-ai")
def update_image_ai_settings(payload: CloudflareImageSettingsUpdate, db: Session = Depends(get_db)) -> dict[str, Any]:
    if payload.cloudflare_api_token is not None and payload.cloudflare_api_token.strip():
        save_encrypted_api_key("cloudflare", payload.cloudflare_api_token.strip())

    if payload.cloudflare_account_id is not None and payload.cloudflare_account_id.strip():
        save_cloudflare_account_id(db, payload.cloudflare_account_id.strip())
    else:
        # Attempt auto-discovery if no account ID stored yet
        token, existing_id, _ = get_effective_cloudflare_credentials(db)
        if token and not existing_id:
            discovered = discover_cloudflare_account_id(token)
            if discovered:
                save_cloudflare_account_id(db, discovered)

    if payload.default_image_model.strip():
        row = db.query(AppSetting).filter(AppSetting.key == "cloudflare_image_model").first()
        if row:
            row.value = payload.default_image_model.strip()
        else:
            db.add(AppSetting(key="cloudflare_image_model", value=payload.default_image_model.strip()))
        db.commit()

    return _get_effective_cloudflare_config(db)


@router.post("/image-ai/test")
def test_image_ai_connection(payload: CloudflareImageTestRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    token, acct, _ = get_effective_cloudflare_credentials(db)
    test_token = (payload.cloudflare_api_token or "").strip() or token
    test_acct = (payload.cloudflare_account_id or "").strip() or acct
    return verify_cloudflare_credentials(test_token, test_acct)


@router.post("/image-ai/clear")
def clear_image_ai_key(db: Session = Depends(get_db)) -> dict[str, Any]:
    clear_encrypted_api_key("cloudflare")
    return _get_effective_cloudflare_config(db)
