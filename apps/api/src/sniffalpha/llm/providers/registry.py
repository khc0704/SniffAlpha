from __future__ import annotations

import json
from typing import Any

from .base import Provider, ProviderError
from .mock import MockProvider

GENERATION_TIMEOUT_S = 120.0
MAX_RETRIES = 2
PROVIDER_LABELS = {"mock": "Mock", "gemini": "Gemini", "anthropic": "Anthropic Claude", "openai": "OpenAI"}
REAL_PROVIDERS = ("gemini", "anthropic", "openai")
PROVIDERS = ("mock", *REAL_PROVIDERS)


def build_provider(name: str, *, api_key: str | None, model: str | None) -> Provider:
    if name == "mock":
        return MockProvider()
    if name not in REAL_PROVIDERS:
        raise ProviderError(f"不支援的 LLM 供應商：{name}")
    if not api_key:
        raise ProviderError(f"{PROVIDER_LABELS[name]} 缺少 API key")
    if name == "gemini":
        from .gemini import GeminiProvider

        return GeminiProvider(api_key=api_key, model=model)
    if name == "anthropic":
        from .anthropic import AnthropicProvider

        return AnthropicProvider(api_key=api_key, model=model)
    from .openai_provider import OpenAIProvider

    return OpenAIProvider(api_key=api_key, model=model)


def parse_json_object(text: str | None, provider: str) -> dict[str, Any]:
    if not text or not text.strip():
        raise ProviderError(f"{PROVIDER_LABELS[provider]} 回傳空白內容")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ProviderError(f"{PROVIDER_LABELS[provider]} 回傳的不是合法 JSON（第 {exc.lineno} 行第 {exc.colno} 欄）") from None
    if not isinstance(data, dict):
        raise ProviderError(f"{PROVIDER_LABELS[provider]} 回傳的 JSON 不是物件")
    return data


def scrub(message: object, secret: str | None, limit: int = 300) -> str:
    text = str(message)
    if secret:
        text = text.replace(secret, "***")
    return text[:limit]
