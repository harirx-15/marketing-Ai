from __future__ import annotations

from typing import Any

GOOGLE_AI_STUDIO_KEY_URL = "https://aistudio.google.com/apikey"


class AIProviderError(Exception):
    def __init__(
        self,
        error_code: str,
        message: str,
        retryable: bool = False,
        action_hint: str = "",
    ) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        self.retryable = retryable
        self.action_hint = action_hint

    def to_dict(self) -> dict[str, Any]:
        return {
            "error_code": self.error_code,
            "message": self.message,
            "retryable": self.retryable,
            "action_hint": self.action_hint,
            "google_ai_studio_url": GOOGLE_AI_STUDIO_KEY_URL,
        }


def classify_ai_error(exc: Exception, provider: str = "google_ai_studio", model: str = "") -> AIProviderError:
    if isinstance(exc, AIProviderError):
        return exc

    raw = str(exc)
    lower = raw.lower()
    exc_name = type(exc).__name__.lower()

    if any(k in lower for k in ("api_key_invalid", "api key not valid", "invalid api key", "401", "unauthorized")):
        return AIProviderError(
            error_code="invalid_key",
            message="The configured AI API key is invalid. Please generate or paste a valid replacement key in Settings.",
            retryable=False,
            action_hint="Open Settings -> AI Configuration and replace your Google AI Studio API key.",
        )

    if any(k in lower for k in ("revoked", "expired", "permission_denied", "403", "forbidden")):
        return AIProviderError(
            error_code="revoked_key",
            message="The API key appears expired, revoked, or lacks permission for this model.",
            retryable=False,
            action_hint="Create a replacement key at Google AI Studio and update it in Settings.",
        )

    if any(k in lower for k in ("quota", "resource_exhausted", "billing", "exceeded your current quota")):
        return AIProviderError(
            error_code="quota_exhausted",
            message="Your Google AI Studio API quota has been exhausted for this key.",
            retryable=False,
            action_hint="Wait for quota reset or replace the key in Settings -> AI Configuration.",
        )

    if any(k in lower for k in ("429", "rate limit", "too many requests")):
        return AIProviderError(
            error_code="rate_limit",
            message="Temporary provider rate limit reached (HTTP 429). Please retry shortly.",
            retryable=True,
            action_hint="Wait a few seconds and click Retry.",
        )

    if any(k in lower for k in ("not found", "unsupported", "is not supported", "404", "model")):
        if "model" in lower or "404" in lower:
            return AIProviderError(
                error_code="unsupported_model",
                message=f"Selected model '{model}' is unavailable or unsupported by {provider}.",
                retryable=False,
                action_hint="Choose a supported model (e.g. gemini-2.5-flash) in Settings.",
            )

    if any(k in exc_name for k in ("timeout", "connect", "network", "dns")) or any(
        k in lower for k in ("timed out", "connection", "name resolution", "network")
    ):
        return AIProviderError(
            error_code="network_error",
            message="Network error while reaching the AI provider.",
            retryable=True,
            action_hint="Check internet connectivity or continue using the offline Python analytical engine.",
        )

    return AIProviderError(
        error_code="provider_error",
        message=f"AI provider call failed ({type(exc).__name__}). Falling back to local analytical engine.",
        retryable=False,
        action_hint="Verify your AI configuration in Settings.",
    )
