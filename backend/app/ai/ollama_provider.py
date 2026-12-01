from __future__ import annotations

import json
from typing import Any
import httpx

from app.ai.error_handler import AIProviderError
from app.core.config import get_settings


def _ollama_url(base_url: str = "") -> str:
    return (base_url or get_settings().ollama_base_url or "http://127.0.0.1:11434").rstrip("/")


def list_ollama_models(base_url: str = "") -> list[dict[str, str]]:
    url = f"{_ollama_url(base_url)}/api/tags"
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(url)
            resp.raise_for_status()
            models = resp.json().get("models") or []
            out = []
            for m in models:
                name = str(m.get("name") or "")
                if name and "embed" not in name.lower():
                    out.append({"id": name, "label": f"Ollama Local: {name}"})
            return out or [{"id": get_settings().ollama_model, "label": f"Ollama Local: {get_settings().ollama_model}"}]
    except Exception:
        mdl = get_settings().ollama_model or "llama3.2:latest"
        return [{"id": mdl, "label": f"Ollama Local: {mdl}"}]


def test_ollama_connection(model: str = "", base_url: str = "") -> dict[str, Any]:
    url = _ollama_url(base_url)
    chosen_model = (model or get_settings().ollama_model or "llama3.2:latest").strip()
    try:
        with httpx.Client(timeout=10.0) as client:
            tags_resp = client.get(f"{url}/api/tags")
            tags_resp.raise_for_status()
            installed = [str(m.get("name")) for m in (tags_resp.json().get("models") or [])]
            if chosen_model not in installed and not any(m.startswith(chosen_model.split(":")[0]) for m in installed):
                return {
                    "connected": False,
                    "provider": "ollama",
                    "model": chosen_model,
                    "details": f"Ollama is running at {url}, but model '{chosen_model}' was not found. Installed: {', '.join(installed) or 'none'}.",
                }
            chat_resp = client.post(
                f"{url}/api/chat",
                json={
                    "model": chosen_model,
                    "messages": [{"role": "user", "content": "Reply with OK"}],
                    "stream": False,
                    "options": {"num_predict": 8, "temperature": 0.0},
                },
                timeout=90.0,
            )
            chat_resp.raise_for_status()
            reply = (chat_resp.json().get("message", {}).get("content") or "").strip()
            return {
                "connected": True,
                "provider": "ollama",
                "model": chosen_model,
                "details": f"Connected to local Ollama ({chosen_model}) at {url}. Reply: '{reply[:20]}'.",
            }
    except Exception as exc:
        return {
            "connected": False,
            "provider": "ollama",
            "model": chosen_model,
            "details": f"Could not connect to Ollama at {url} ({type(exc).__name__}). Ensure Ollama is running.",
        }


def generate_ollama_response(
    model: str,
    system_prompt: str,
    user_prompt: str,
    base_url: str = "",
    expect_json: bool = True,
) -> dict[str, Any]:
    url = f"{_ollama_url(base_url)}/api/chat"
    chosen_model = (model or get_settings().ollama_model or "llama3.2:latest").strip()
    payload: dict[str, Any] = {
        "model": chosen_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "stream": False,
        "options": {"temperature": 0.2},
    }
    if expect_json:
        payload["format"] = "json"

    try:
        with httpx.Client(timeout=90.0) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            text = (resp.json().get("message", {}).get("content") or "").strip()
            if expect_json:
                cleaned = text.strip("`").strip()
                if cleaned.startswith("json"):
                    cleaned = cleaned[4:].strip()
                parsed = json.loads(cleaned)
                return parsed if isinstance(parsed, dict) else {"answer": text}
            return {"answer": text}
    except Exception as exc:
        raise AIProviderError(
            "ollama_error",
            f"Local Ollama ({chosen_model}) unavailable: {type(exc).__name__}",
            retryable=False,
        ) from exc
