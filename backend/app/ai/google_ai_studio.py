from __future__ import annotations

import json
import time
from typing import Any
from google import genai
from google.genai import types

from app.ai.error_handler import AIProviderError, classify_ai_error

SUPPORTED_GOOGLE_MODELS = [
    {"id": "gemini-2.5-flash", "label": "Gemini 2.5 Flash (Recommended — Fast & Balanced)"},
    {"id": "gemini-2.5-pro", "label": "Gemini 2.5 Pro (Deep Reasoning)"},
    {"id": "gemini-2.0-flash", "label": "Gemini 2.0 Flash"},
    {"id": "gemini-2.0-flash-lite", "label": "Gemini 2.0 Flash Lite"},
]

DEFAULT_GOOGLE_MODEL = "gemini-2.5-flash"


def test_google_ai_connection(api_key: str, model: str = DEFAULT_GOOGLE_MODEL) -> dict[str, Any]:
    clean_key = (api_key or "").strip()
    if not clean_key:
        err = AIProviderError(
            "missing_key",
            "No Google AI Studio API key is configured.",
            retryable=False,
            action_hint="Paste a Google AI Studio key and click Test Connection.",
        )
        return {"connected": False, "model": model, **err.to_dict()}

    chosen_model = (model or DEFAULT_GOOGLE_MODEL).strip()
    try:
        client = genai.Client(api_key=clean_key)
        res = client.models.generate_content(
            model=chosen_model,
            contents="Respond with exact word OK.",
            config=types.GenerateContentConfig(temperature=0.0, max_output_tokens=8),
        )
        text = (res.text or "").strip()
        return {
            "connected": True,
            "model": chosen_model,
            "details": f"Successfully connected to Google AI Studio ({chosen_model}). Response: '{text[:20]}'.",
        }
    except Exception as exc:
        classified = classify_ai_error(exc, provider="google_ai_studio", model=chosen_model)
        return {"connected": False, "model": chosen_model, **classified.to_dict()}


def list_google_ai_models(api_key: str = "") -> list[dict[str, str]]:
    """Return curated supported Gemini models, enriched by live API listing when key is valid."""
    clean_key = (api_key or "").strip()
    if not clean_key:
        return SUPPORTED_GOOGLE_MODELS
    try:
        client = genai.Client(api_key=clean_key)
        live: list[dict[str, str]] = []
        for m in client.models.list():
            name = getattr(m, "name", "") or ""
            short = name.replace("models/", "")
            if "gemini" in short.lower() and not any(x in short.lower() for x in ("embedding", "vision", "aqa", "imagen")):
                live.append({"id": short, "label": getattr(m, "display_name", short) or short})
        return live[:15] if live else SUPPORTED_GOOGLE_MODELS
    except Exception:
        return SUPPORTED_GOOGLE_MODELS


def generate_google_ai_response(
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    expect_json: bool = True,
) -> dict[str, Any]:
    clean_key = (api_key or "").strip()
    if not clean_key:
        raise AIProviderError("missing_key", "Google AI Studio API key is not configured.")

    chosen_model = (model or DEFAULT_GOOGLE_MODEL).strip()
    last_err: AIProviderError | None = None

    # Bounded backoff ONLY for transient rate limits / network hiccups; NEVER retry invalid/revoked keys
    for attempt in range(2):
        try:
            client = genai.Client(api_key=clean_key)
            cfg = types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.2,
                response_mime_type="application/json" if expect_json else "text/plain",
            )
            res = client.models.generate_content(
                model=chosen_model,
                contents=user_prompt,
                config=cfg,
            )
            text = (res.text or "").strip()
            if expect_json:
                cleaned = text.strip("`").strip()
                if cleaned.startswith("json"):
                    cleaned = cleaned[4:].strip()
                parsed = json.loads(cleaned)
                if isinstance(parsed, dict):
                    return parsed
                return {"answer": text}
            return {"answer": text}
        except Exception as exc:
            classified = classify_ai_error(exc, provider="google_ai_studio", model=chosen_model)
            last_err = classified
            if not classified.retryable or attempt == 1:
                raise classified from exc
            time.sleep(1.5 * (attempt + 1))

    raise last_err or AIProviderError("provider_error", "Google AI Studio request failed.")
