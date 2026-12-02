from __future__ import annotations

import asyncio
from typing import Any

import httpx2
import openai

from .base import LlmRequest, LlmResult, ProviderError
from .registry import (
    GENERATION_TIMEOUT_S,
    MAX_RETRIES,
    connection_error,
    http_error,
    parse_json_object,
    timeout_error,
)

DEFAULT_MODEL = "gpt-5.5"
BASE_URL = "https://api.openai.com/v1"


class OpenAIProvider:
    name = "openai"
    is_mock = False

    def __init__(
        self,
        *,
        api_key: str,
        model: str | None = None,
        http_client: httpx2.AsyncClient | None = None,
        timeout_s: float = GENERATION_TIMEOUT_S,
        max_retries: int = MAX_RETRIES,
    ) -> None:
        self.model = model or DEFAULT_MODEL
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
        self._client = openai.AsyncOpenAI(**options)

    def request_params(self, req: LlmRequest) -> dict[str, Any]:
        return {
            "model": self.model,
            "instructions": req.system,
            "input": req.user,
            "store": False,
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": req.schema_name,
                    "schema": req.schema,
                    "strict": True,
                }
            },
        }

    async def generate(self, req: LlmRequest) -> LlmResult:
        try:
            resp = await asyncio.wait_for(
                self._client.responses.create(**self.request_params(req)), self._timeout_s
            )
        except (TimeoutError, openai.APITimeoutError):
            raise timeout_error(self.name, self._timeout_s) from None
        except openai.APIStatusError as exc:
            raise http_error(self.name, exc.status_code, self.model, exc.message, self._secret) from None
        except openai.APIConnectionError as exc:
            raise connection_error(self.name, exc, self._secret) from None

        refusals = [
            part.refusal
            for item in resp.output
            if item.type == "message"
            for part in item.content
            if part.type == "refusal"
        ]
        if refusals:
            raise ProviderError("OpenAI 拒絕回應這個請求，請改用其他供應商或調整輸入")
        if resp.status == "incomplete":
            reason = resp.incomplete_details.reason if resp.incomplete_details else None
            if reason == "content_filter":
                raise ProviderError("OpenAI 因內容政策中止輸出")
            raise ProviderError("OpenAI 輸出超過長度上限，內容被截斷")
        if resp.status == "failed":
            code = resp.error.code if resp.error else "unknown"
            raise ProviderError(f"OpenAI 產生失敗（{code}）")

        text = resp.output_text
        data = parse_json_object(text, self.name)
        usage = resp.usage
        return LlmResult(
            text=text,
            data=data,
            model=resp.model or self.model,
            input_tokens=usage.input_tokens if usage else None,
            output_tokens=usage.output_tokens if usage else None,
        )
