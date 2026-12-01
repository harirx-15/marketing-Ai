from __future__ import annotations

import json
import time
from typing import Any
import httpx

from app.ai.error_handler import AIProviderError, classify_ai_error
from app.ai.google_ai_studio import DEFAULT_GOOGLE_MODEL, generate_google_ai_response, test_google_ai_connection
from app.ai.ollama_provider import generate_ollama_response, test_ollama_connection


def call_ai_provider(
    provider: str,
    api_key: str,
    model: str,
    base_url: str,
    system_prompt: str,
    user_prompt: str,
    expect_json: bool = True,
) -> dict[str, Any]:
    prov = (provider or "none").lower()
    if prov == "ollama":
        return generate_ollama_response(
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            base_url=base_url,
            expect_json=expect_json,
        )
    if prov in ("gemini", "google_ai_studio"):
        return generate_google_ai_response(
            api_key=api_key,
            model=model or DEFAULT_GOOGLE_MODEL,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            expect_json=expect_json,
        )

    if prov in ("openai", "openai_compatible"):
        url = (base_url or "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
        mdl = model or "gpt-4o-mini"
        for attempt in range(2):
            try:
                with httpx.Client(timeout=25.0) as client:
                    resp = client.post(
                        url,
                        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                        json={
                            "model": mdl,
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt},
                            ],
                            **({"response_format": {"type": "json_object"}} if expect_json else {}),
                            "temperature": 0.2,
                        },
                    )
                    resp.raise_for_status()
                    text = resp.json()["choices"][0]["message"]["content"]
                    return json.loads(text) if expect_json else {"answer": text}
            except Exception as exc:
                classified = classify_ai_error(exc, provider=prov, model=mdl)
                if not classified.retryable or attempt == 1:
                    raise classified from exc
                time.sleep(1.5)

    if prov == "anthropic":
        mdl = model or "claude-3-5-haiku-latest"
        try:
            with httpx.Client(timeout=25.0) as client:
                resp = client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                        "content-type": "application/json",
                    },
                    json={
                        "model": mdl,
                        "max_tokens": 1200,
                        "system": system_prompt,
                        "messages": [{"role": "user", "content": user_prompt}],
                    },
                )
                resp.raise_for_status()
                text = resp.json()["content"][0]["text"].strip().strip("`")
                if text.startswith("json"):
                    text = text[4:].strip()
                return json.loads(text) if expect_json else {"answer": text}
        except Exception as exc:
            raise classify_ai_error(exc, provider=prov, model=mdl) from exc

    raise AIProviderError("unsupported_provider", f"Provider '{provider}' is not configured.")


def test_provider_connection(provider: str, api_key: str, model: str, base_url: str = "") -> dict[str, Any]:
    prov = (provider or "none").lower()
    if prov == "none":
        return {"connected": False, "provider": "none", "details": "AI provider is set to None (Offline Python Engine)."}
    if prov == "ollama":
        return test_ollama_connection(model=model, base_url=base_url)
    if prov in ("gemini", "google_ai_studio"):
        return {"provider": prov, **test_google_ai_connection(api_key, model or DEFAULT_GOOGLE_MODEL)}
    if prov in ("openai", "openai_compatible"):
        if not api_key:
            return {"connected": False, "provider": prov, "details": "Missing API key."}
        try:
            call_ai_provider(prov, api_key, model or "gpt-4o-mini", base_url, "Return JSON.", '{"ping":true}', expect_json=True)
            return {"connected": True, "provider": prov, "details": f"Connected to {prov}."}
        except AIProviderError as err:
            return {"connected": False, "provider": prov, **err.to_dict()}
    if prov == "anthropic":
        if not api_key:
            return {"connected": False, "provider": prov, "details": "Missing API key."}
        try:
            call_ai_provider(prov, api_key, model or "claude-3-5-haiku-latest", base_url, "Reply OK.", "OK", expect_json=False)
            return {"connected": True, "provider": prov, "details": "Connected to Anthropic."}
        except AIProviderError as err:
            return {"connected": False, "provider": prov, **err.to_dict()}
    return {"connected": False, "provider": prov, "details": f"Unsupported provider '{prov}'."}
