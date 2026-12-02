from __future__ import annotations

import asyncio

import httpx2
from google import genai
from google.genai import errors, types

from .base import LlmRequest, LlmResult, ProviderError
from .registry import (
    GENERATION_TIMEOUT_S,
    MAX_RETRIES,
    connection_error,
    http_error,
    parse_json_object,
    timeout_error,
)

DEFAULT_MODEL = "gemini-flash-latest"
BASE_URL = "https://generativelanguage.googleapis.com/"
BLOCKED_FINISH_REASONS = {"SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII", "LANGUAGE"}


def _enum_name(value: object) -> str | None:
    if value is None:
        return None
    return str(getattr(value, "value", value))


class GeminiProvider:
    name = "gemini"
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
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                base_url=BASE_URL,
                timeout=int(timeout_s * 1000),
                retry_options=types.HttpRetryOptions(attempts=max_retries + 1),
                httpx_async_client=http_client,
            ),
        )

    async def generate(self, req: LlmRequest) -> LlmResult:
        config = types.GenerateContentConfig(
            system_instruction=req.system,
            response_mime_type="application/json",
            response_json_schema=req.schema,
        )
        try:
            resp = await asyncio.wait_for(
                self._client.aio.models.generate_content(model=self.model, contents=req.user, config=config),
                self._timeout_s,
            )
        except TimeoutError:
            raise timeout_error(self.name, self._timeout_s) from None
        except errors.APIError as exc:
            status = 401 if exc.code == 400 and "API key" in (exc.message or "") else exc.code
            raise http_error(self.name, status, self.model, exc.message or exc.status, self._secret) from None
        except httpx2.TimeoutException:
            raise timeout_error(self.name, self._timeout_s) from None
        except (httpx2.HTTPError, OSError) as exc:
            raise connection_error(self.name, exc, self._secret) from None

        block = _enum_name(resp.prompt_feedback.block_reason) if resp.prompt_feedback else None
        if block:
            raise ProviderError(f"Gemini 拒絕處理這個請求（{block}）")
        if not resp.candidates:
            raise ProviderError("Gemini 沒有回傳任何候選內容")
        finish = _enum_name(resp.candidates[0].finish_reason)
        if finish in BLOCKED_FINISH_REASONS:
            raise ProviderError(f"Gemini 因安全政策拒絕輸出（{finish}）")
        if finish == "MAX_TOKENS":
            raise ProviderError("Gemini 輸出超過長度上限，內容被截斷")

        text = resp.text or ""
        data = parse_json_object(text, self.name)
        usage = resp.usage_metadata
        output_tokens = None
        if usage is not None and usage.candidates_token_count is not None:
            output_tokens = usage.candidates_token_count + (usage.thoughts_token_count or 0)
        return LlmResult(
            text=text,
            data=data,
            model=resp.model_version or self.model,
            input_tokens=usage.prompt_token_count if usage else None,
            output_tokens=output_tokens,
        )
