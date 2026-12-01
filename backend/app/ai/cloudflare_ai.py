from __future__ import annotations

import base64
import io
import logging
from typing import Any

import httpx
from PIL import Image as PILImage
from sqlalchemy.orm import Session

from app.ai.error_handler import AIProviderError
from app.ai.key_manager import get_effective_api_key, mask_api_key
from app.core.config import get_settings
from app.models.models import AppSetting

logger = logging.getLogger("marketingflow.cloudflare_ai")

CLOUDFLARE_API_BASE = "https://api.cloudflare.com/client/v4"
CLOUDFLARE_DASHBOARD_URL = "https://dash.cloudflare.com/"

DEFAULT_CLOUDFLARE_IMAGE_MODEL = "@cf/black-forest-labs/flux-1-schnell"
CLOUDFLARE_IMG2IMG_MODEL = "@cf/stabilityai/stable-diffusion-xl-base-1.0"

CLOUDFLARE_IMAGE_MODELS = [
    {
        "id": "@cf/black-forest-labs/flux-1-schnell",
        "label": "Cloudflare FLUX.1 Schnell (Recommended — High Quality)",
        "provider": "cloudflare",
        "is_default": True,
    },
    {
        "id": "@cf/bytedance/stable-diffusion-xl-lightning",
        "label": "Cloudflare SDXL Lightning (Ultra Fast)",
        "provider": "cloudflare",
        "is_default": False,
    },
    {
        "id": "@cf/stabilityai/stable-diffusion-xl-base-1.0",
        "label": "Cloudflare Stable Diffusion XL 1.0",
        "provider": "cloudflare",
        "is_default": False,
    },
    {
        "id": "@cf/lykon/dreamshaper-8-lcm",
        "label": "Cloudflare DreamShaper 8 LCM (Creative / Stylized)",
        "provider": "cloudflare",
        "is_default": False,
    },
]

# Pixel sizes tuned for Cloudflare Workers AI diffusion models (divisible by 64)
CLOUDFLARE_ASPECT_DIMENSIONS: dict[str, tuple[int, int]] = {
    "1:1": (1024, 1024),
    "4:5": (896, 1088),
    "3:4": (896, 1152),
    "9:16": (768, 1344),
    "16:9": (1344, 768),
    "3:2": (1152, 768),
    "4:3": (1152, 896),
}


def is_cloudflare_image_model(model_id: str) -> bool:
    return (model_id or "").strip().startswith("@cf/")


def get_effective_cloudflare_credentials(db: Session | None = None) -> tuple[str, str, str]:
    """Return (api_token, account_id, source) from encrypted store + DB settings + env."""
    token, source = get_effective_api_key("cloudflare")
    account_id = ""
    if db is not None:
        row = db.query(AppSetting).filter(AppSetting.key == "cloudflare_account_id").first()
        if row and row.value:
            account_id = row.value.strip()
    if not account_id:
        account_id = get_settings().cloudflare_account_id.strip()
    return token.strip(), account_id, source


def save_cloudflare_account_id(db: Session, account_id: str) -> str:
    clean_id = (account_id or "").strip()
    row = db.query(AppSetting).filter(AppSetting.key == "cloudflare_account_id").first()
    if row:
        row.value = clean_id
    else:
        db.add(AppSetting(key="cloudflare_account_id", value=clean_id))
    db.commit()
    return clean_id


def discover_cloudflare_account_id(api_token: str) -> str:
    """Attempt to read the first accessible Cloudflare Account ID if token permits Account:Read."""
    token = (api_token or "").strip()
    if not token:
        return ""
    try:
        resp = httpx.get(
            f"{CLOUDFLARE_API_BASE}/accounts",
            headers={"Authorization": f"Bearer {token}"},
            timeout=15.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            results = data.get("result") or []
            if isinstance(results, list) and results and results[0].get("id"):
                return str(results[0]["id"]).strip()
    except Exception:
        pass
    return ""


def verify_cloudflare_credentials(api_token: str, account_id: str = "") -> dict[str, Any]:
    """Verify Cloudflare token validity and optional Workers AI account access."""
    token = (api_token or "").strip()
    if not token:
        return {
            "connected": False,
            "token_valid": False,
            "account_id_configured": bool(account_id),
            "masked_account_id": mask_api_key(account_id),
            "error_code": "missing_key",
            "message": "No Cloudflare API token is configured.",
            "action_hint": "Paste your Cloudflare API token and Account ID in Settings -> Cloudflare Workers AI.",
        }

    headers = {"Authorization": f"Bearer {token}"}
    try:
        verify_resp = httpx.get(f"{CLOUDFLARE_API_BASE}/user/tokens/verify", headers=headers, timeout=15.0)
    except Exception as exc:
        return {
            "connected": False,
            "token_valid": False,
            "account_id_configured": bool(account_id),
            "masked_account_id": mask_api_key(account_id),
            "error_code": "network_error",
            "message": f"Network error reaching Cloudflare API: {exc}",
            "action_hint": "Verify internet connectivity and retry.",
        }

    if verify_resp.status_code in (401, 403):
        return {
            "connected": False,
            "token_valid": False,
            "account_id_configured": bool(account_id),
            "masked_account_id": mask_api_key(account_id),
            "error_code": "invalid_key",
            "message": "Cloudflare rejected the API token.",
            "action_hint": "Generate a valid Workers AI API token in Cloudflare Dashboard -> My Profile -> API Tokens.",
        }

    verify_json = verify_resp.json() if verify_resp.headers.get("content-type", "").startswith("application/json") else {}
    token_active = bool(verify_json.get("success")) and (verify_json.get("result", {}).get("status") == "active")
    if not token_active:
        return {
            "connected": False,
            "token_valid": False,
            "account_id_configured": bool(account_id),
            "masked_account_id": mask_api_key(account_id),
            "error_code": "invalid_key",
            "message": "Cloudflare API token is inactive or invalid.",
            "action_hint": "Create or roll an active token with Workers AI permissions.",
        }

    resolved_account_id = (account_id or "").strip() or discover_cloudflare_account_id(token)
    if not resolved_account_id:
        return {
            "connected": False,
            "token_valid": True,
            "account_id_configured": False,
            "masked_account_id": "",
            "error_code": "missing_account_id",
            "message": "Cloudflare API token is active, but a Cloudflare Account ID is required to run Workers AI.",
            "action_hint": (
                "Copy your 32-character Account ID from dash.cloudflare.com (right sidebar under Overview or in the URL) "
                "and paste it into Settings -> Cloudflare Account ID."
            ),
        }

    # Test Workers AI endpoint access for that Account ID
    try:
        ai_check = httpx.get(
            f"{CLOUDFLARE_API_BASE}/accounts/{resolved_account_id}/ai/models/search",
            params={"per_page": 1, "task": "Text-to-Image"},
            headers=headers,
            timeout=15.0,
        )
        if ai_check.status_code == 200:
            return {
                "connected": True,
                "token_valid": True,
                "account_id_configured": True,
                "masked_account_id": mask_api_key(resolved_account_id),
                "details": f"Cloudflare Workers AI connected and verified ({mask_api_key(resolved_account_id)}).",
            }
        if ai_check.status_code in (401, 403):
            return {
                "connected": False,
                "token_valid": True,
                "account_id_configured": True,
                "masked_account_id": mask_api_key(resolved_account_id),
                "error_code": "permission_denied",
                "message": "Token is active, but lacks Workers AI access for this Account ID (HTTP 403).",
                "action_hint": "Verify the Account ID matches the account your token has Workers AI:Edit permissions on.",
            }
        return {
            "connected": False,
            "token_valid": True,
            "account_id_configured": True,
            "masked_account_id": mask_api_key(resolved_account_id),
            "error_code": "provider_error",
            "message": f"Cloudflare returned HTTP {ai_check.status_code}: {ai_check.text[:200]}",
            "action_hint": "Verify your Cloudflare Account ID.",
        }
    except Exception as exc:
        return {
            "connected": False,
            "token_valid": True,
            "account_id_configured": True,
            "masked_account_id": mask_api_key(resolved_account_id),
            "error_code": "network_error",
            "message": f"Could not reach Cloudflare Workers AI: {exc}",
            "action_hint": "Check network access to api.cloudflare.com.",
        }


def _extract_error_message(resp: httpx.Response) -> str:
    try:
        data = resp.json()
        errs = data.get("errors") or []
        if errs and isinstance(errs, list):
            parts = [f"{e.get('message', '')} (code {e.get('code', '')})".strip() for e in errs]
            return "; ".join(parts)
    except Exception:
        pass
    return resp.text[:250] or f"HTTP {resp.status_code}"


def _classify_cloudflare_http_error(resp: httpx.Response, model: str) -> AIProviderError:
    detail = _extract_error_message(resp)
    if resp.status_code == 400:
        return AIProviderError(
            "invalid_request",
            f"Cloudflare rejected the image request parameters for '{model}': {detail}",
            action_hint="Check that the prompt is non-empty and supported by the selected model.",
        )
    if resp.status_code == 401:
        return AIProviderError(
            "invalid_key",
            f"Cloudflare authentication failed: {detail}",
            action_hint="Verify your Cloudflare API token in Settings.",
        )
    if resp.status_code == 403:
        return AIProviderError(
            "permission_denied",
            f"Cloudflare Workers AI access denied: {detail}",
            action_hint="Ensure your token has 'Workers AI: Read & Edit' permission and the Account ID is accurate.",
        )
    if resp.status_code == 429:
        return AIProviderError(
            "quota_exceeded",
            f"Cloudflare Workers AI daily Neuron quota or rate limit reached: {detail}",
            retryable=True,
            action_hint="Wait a moment and retry, or upgrade your Cloudflare Workers AI plan.",
        )
    if resp.status_code == 404:
        return AIProviderError(
            "invalid_model",
            f"Cloudflare model '{model}' or Account ID was not found: {detail}",
            action_hint="Double check your Cloudflare Account ID and selected Workers AI model.",
        )
    return AIProviderError(
        "provider_error",
        f"Cloudflare Workers AI error ({resp.status_code}): {detail}",
        retryable=resp.status_code >= 500,
    )


def _normalize_output_to_png(raw_bytes: bytes, target_aspect: str = "1:1") -> bytes:
    """Convert JPEG/PNG output from Cloudflare models to clean PNG matching requested aspect if needed."""
    with PILImage.open(io.BytesIO(raw_bytes)) as img:
        img = img.convert("RGB")
        # If FLUX returns 1024x1024 and user asked for non-square aspect ratio, center-crop cleanly
        if target_aspect in ("4:5", "3:4", "9:16", "16:9", "3:2"):
            w, h = img.size
            ratios = {
                "4:5": 4 / 5,
                "3:4": 3 / 4,
                "9:16": 9 / 16,
                "16:9": 16 / 9,
                "3:2": 3 / 2,
            }
            desired = ratios[target_aspect]
            current = w / h
            if abs(current - desired) > 0.08:
                if current > desired:
                    new_w = int(h * desired)
                    left = (w - new_w) // 2
                    img = img.crop((left, 0, left + new_w, h))
                else:
                    new_h = int(w / desired)
                    top = (h - new_h) // 2
                    img = img.crop((0, top, w, top + new_h))
        out = io.BytesIO()
        img.save(out, format="PNG")
        return out.getvalue()


def _build_cloudflare_generation_payload(
    model: str,
    prompt: str,
    width: int,
    height: int,
    negative_prompt: str,
) -> dict[str, Any]:
    """Build strictly schema-compliant payload without unsupported properties like seed."""
    clean_prompt = (prompt or "").strip()
    if not clean_prompt:
        raise AIProviderError(
            "invalid_request",
            "Image prompt cannot be empty.",
            action_hint="Enter a descriptive prompt before generating an image.",
        )

    if "flux-1-schnell" in model:
        # Strict schema: additionalProperties=False; supports ONLY prompt (<=2048 chars) and steps (<=8)
        return {
            "prompt": clean_prompt[:2048],
            "steps": 6,
        }
    if "lightning" in model or "dreamshaper" in model:
        return {
            "prompt": clean_prompt,
            "negative_prompt": negative_prompt,
            "width": width,
            "height": height,
            "num_steps": 6 if "lightning" in model else 8,
        }
    if "stable-diffusion-xl-base-1.0" in model:
        return {
            "prompt": clean_prompt,
            "negative_prompt": negative_prompt,
            "width": width,
            "height": height,
            "num_steps": 20,
            "guidance": 7.5,
        }
    return {"prompt": clean_prompt[:2048]}


def _parse_cloudflare_image_response(resp: httpx.Response, model: str) -> bytes:
    """Extract raw image bytes from either Cloudflare JSON base64 or direct binary responses."""
    ctype = (resp.headers.get("content-type") or "").lower()
    if "application/json" in ctype:
        body = resp.json()
        b64_img = (body.get("result") or {}).get("image")
        if not b64_img:
            raise AIProviderError(
                "empty_response",
                f"Cloudflare model {model} returned JSON without image payload.",
            )
        return base64.b64decode(b64_img)
    if not resp.content:
        raise AIProviderError("empty_response", "Cloudflare Workers AI returned empty image bytes.")
    return resp.content


def generate_cloudflare_images(
    api_token: str,
    account_id: str,
    prompt: str,
    model: str = DEFAULT_CLOUDFLARE_IMAGE_MODEL,
    aspect_ratio: str = "1:1",
    number_of_images: int = 1,
    negative_prompt: str = "blurry, low quality, distorted text, watermark, deformed",
) -> list[bytes]:
    """Generate 1..4 marketing images via Cloudflare Workers AI REST API."""
    token = (api_token or "").strip()
    acct = (account_id or "").strip() or discover_cloudflare_account_id(token)

    if not token:
        raise AIProviderError(
            "missing_key",
            "Cloudflare API token is not configured.",
            action_hint="Configure your Cloudflare API token in Settings -> Cloudflare Workers AI.",
        )
    if not acct:
        raise AIProviderError(
            "missing_account_id",
            "Cloudflare Account ID is missing. Your Cloudflare API token is saved and active, but Workers AI requires your 32-character Cloudflare Account ID.",
            action_hint="Copy your Account ID from dash.cloudflare.com and enter it in Settings -> Cloudflare Workers AI (Image Generation).",
        )

    chosen_model = (model or DEFAULT_CLOUDFLARE_IMAGE_MODEL).strip()
    url = f"{CLOUDFLARE_API_BASE}/accounts/{acct}/ai/run/{chosen_model}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    width, height = CLOUDFLARE_ASPECT_DIMENSIONS.get(aspect_ratio, (1024, 1024))
    count = max(1, min(4, int(number_of_images or 1)))
    payload = _build_cloudflare_generation_payload(
        model=chosen_model,
        prompt=prompt,
        width=width,
        height=height,
        negative_prompt=negative_prompt,
    )
    outputs: list[bytes] = []

    with httpx.Client(timeout=90.0) as client:
        for _ in range(count):
            try:
                resp = client.post(url, headers=headers, json=payload)
            except Exception as exc:
                raise AIProviderError(
                    "network_error",
                    f"Network error calling Cloudflare Workers AI: {exc}",
                    retryable=True,
                )

            if resp.status_code >= 400:
                raise _classify_cloudflare_http_error(resp, chosen_model)

            raw_bytes = _parse_cloudflare_image_response(resp, chosen_model)
            outputs.append(_normalize_output_to_png(raw_bytes, target_aspect=aspect_ratio))

    return outputs


def edit_cloudflare_image(
    api_token: str,
    account_id: str,
    source_bytes: bytes,
    edit_instructions: str,
    aspect_ratio: str = "1:1",
    negative_prompt: str = "blurry, distorted, low quality",
) -> bytes:
    """Transform/edit an existing image via Cloudflare Workers AI img2img."""
    token = (api_token or "").strip()
    acct = (account_id or "").strip() or discover_cloudflare_account_id(token)

    if not token:
        raise AIProviderError(
            "missing_key",
            "Cloudflare API token is not configured.",
            action_hint="Configure your Cloudflare API token in Settings -> Cloudflare Workers AI.",
        )
    if not acct:
        raise AIProviderError(
            "missing_account_id",
            "Cloudflare Account ID is missing. Enter your 32-character Cloudflare Account ID in Settings.",
        )
    clean_instructions = (edit_instructions or "").strip()
    if not clean_instructions:
        raise AIProviderError("invalid_request", "Edit instructions cannot be empty.")

    # Normalize source image to RGB PNG for img2img stability
    with PILImage.open(io.BytesIO(source_bytes)) as src_img:
        src_img = src_img.convert("RGB")
        src_img.thumbnail((768, 768))
        buf = io.BytesIO()
        src_img.save(buf, format="PNG")
        img_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    url = f"{CLOUDFLARE_API_BASE}/accounts/{acct}/ai/run/{CLOUDFLARE_IMG2IMG_MODEL}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    payload = {
        "prompt": clean_instructions,
        "negative_prompt": negative_prompt,
        "image_b64": img_b64,
        "strength": 0.65,
        "num_steps": 20,
    }

    try:
        resp = httpx.post(url, headers=headers, json=payload, timeout=90.0)
    except Exception as exc:
        raise AIProviderError("network_error", f"Network error calling Cloudflare Workers AI img2img: {exc}", retryable=True)

    if resp.status_code >= 400:
        raise _classify_cloudflare_http_error(resp, CLOUDFLARE_IMG2IMG_MODEL)

    raw_bytes = _parse_cloudflare_image_response(resp, CLOUDFLARE_IMG2IMG_MODEL)
    return _normalize_output_to_png(raw_bytes, target_aspect=aspect_ratio)
