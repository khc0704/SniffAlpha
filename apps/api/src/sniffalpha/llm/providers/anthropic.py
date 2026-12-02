from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

import anthropic
import httpx2

from .base import LlmRequest, LlmResult, ProviderError
from .registry import (
    GENERATION_TIMEOUT_S,
    MAX_RETRIES,
    connection_error,
    http_error,
    parse_json_object,
    timeout_error,
)

DEFAULT_MODEL = "claude-opus-5-5"
BASE_URL = "https://api.anthropic.com"
MAX_TOKENS = 16000
FALLBACK_BETA = "server-side-fallback-2026-07-01"
EFFORT_LEVELS = ("low", "medium", "high", "xhigh", "max")
DEFAULT_STEP_EFFORT: dict[str, str] = {"report-writer": "high"}


def _check_effort(value: str | None) -> str | None:
    if value is not None and value not in EFFORT_LEVELS:
        raise ValueError(f"effort 必須是 {', '.join(EFFORT_LEVELS)} 之一")
    return value


class AnthropicProvider:
    name = "anthropic"
    is_mock = False

    def __init__(
        self,
        *,
        api_key: str,
        model: str | None = None,
        http_client: httpx2.AsyncClient | None = None,
        timeout_s: float = GENERATION_TIMEOUT_S,
        max_retries: int = MAX_RETRIES,
        effort: str | None = None,
        step_effort: Mapping[str, str] | None = None,
    ) -> None:
        self.model = model or DEFAULT_MODEL
        self.effort = _check_effort(effort)
        self.step_effort = {
            step: _check_effort(level)
            for step, level in (DEFAULT_STEP_EFFORT if step_effort is None else step_effort).items()
        }
        self._secret = api_key
        self._timeout_s = timeout_s
        options: dict[str, Any] = {
            "api_key": api_key,
            "base_url": BASE_URL,
            "timeout": timeout_s,
            "max_retries": max_retries,
        }
        if http_client is not None:
            options["http_client"] = http_client
        self._client = anthropic.AsyncAnthropic(**options)

    def effort_for(self, step: str) -> str | None:
        return self.step_effort.get(step, self.effort)

    def request_params(self, req: LlmRequest) -> dict[str, Any]:
        output_config: dict[str, Any] = {"format": {"type": "json_schema", "schema": req.schema}}
        effort = self.effort_for(req.step)
        if effort is not None:
            output_config["effort"] = effort
        return {
            "model": self.model,
            "max_tokens": MAX_TOKENS,
            "betas": [FALLBACK_BETA],
            "fallbacks": "default",
            "thinking": {"type": "adaptive"},
            "system": [{"type": "text", "text": req.system, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": "user", "content": req.user}],
            "output_config": output_config,
        }

    async def generate(self, req: LlmRequest) -> LlmResult:
        try:
            resp = await asyncio.wait_for(
                self._client.beta.messages.create(**self.request_params(req)), self._timeout_s
            )
        except (TimeoutError, anthropic.APITimeoutError):
            raise timeout_error(self.name, self._timeout_s) from None
        except anthropic.APIStatusError as exc:
            raise http_error(self.name, exc.status_code, self.model, exc.message, self._secret) from None
        except anthropic.APIConnectionError as exc:
            raise connection_error(self.name, exc, self._secret) from None

        if resp.stop_reason == "refusal":
            category = resp.stop_details.category if resp.stop_details else None
            suffix = f"（{category}）" if category else ""
            raise ProviderError(f"Claude 拒絕回應這個請求{suffix}，請改用其他供應商或調整輸入")
        if resp.stop_reason == "max_tokens":
            raise ProviderError("Claude 輸出超過長度上限，內容被截斷")

        text = "".join(block.text for block in resp.content if block.type == "text")
        data = parse_json_object(text, self.name)
        usage = resp.usage
        input_tokens = (
            usage.input_tokens
            + (usage.cache_creation_input_tokens or 0)
            + (usage.cache_read_input_tokens or 0)
        )
        return LlmResult(
            text=text,
            data=data,
            model=resp.model or self.model,
            input_tokens=input_tokens,
            output_tokens=usage.output_tokens,
        )
