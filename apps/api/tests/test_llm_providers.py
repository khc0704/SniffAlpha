from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from typing import Any

import httpx2
import pytest

from sniffalpha.llm.providers import LlmRequest, MockProvider, ProviderError
from sniffalpha.llm.providers.anthropic import FALLBACK_BETA, AnthropicProvider
from sniffalpha.llm.providers.gemini import GeminiProvider
from sniffalpha.llm.providers.openai_provider import OpenAIProvider
from sniffalpha.llm.providers.registry import build_provider
from sniffalpha.llm.schemas import SkillOutput, strict_json_schema

API_KEY = "sk-test-SECRET-0123456789"
SYSTEM = "你是 SniffAlpha 的研究助理。只用 ## Evidence 裡的資料。"
USER = '## Evidence\n[{"id": "deriv.funding_rate", "value": 0.01}]'
SKILL_SCHEMA = strict_json_schema(SkillOutput)
SKILL_JSON = {
    "skill": "derivatives-positioning",
    "stance": "bullish",
    "confidence": "medium",
    "findings": [{"point": "資金費率 0.01%", "evidence_ids": ["deriv.funding_rate"]}],
    "risks": [],
    "matrix": [],
    "notes": "",
}

Handler = Callable[[httpx2.Request], Any]


class FakeApi:
    def __init__(self, *responses: httpx2.Response | Handler) -> None:
        self.responses = list(responses)
        self.requests: list[httpx2.Request] = []

    async def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        nxt = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if callable(nxt):
            result = nxt(request)
            return await result if asyncio.iscoroutine(result) else result
        return nxt

    def client(self) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(transport=httpx2.MockTransport(self.handle))

    @property
    def body(self) -> dict[str, Any]:
        return json.loads(self.requests[-1].content)


def request() -> LlmRequest:
    return LlmRequest(
        step="derivatives-positioning",
        system=SYSTEM,
        user=USER,
        schema_name="SkillOutput",
        schema=SKILL_SCHEMA,
        context={"evidence": [{"id": "deriv.funding_rate"}], "secret_context": "never-send"},
    )


def request_for(step: str) -> LlmRequest:
    return LlmRequest(step=step, system=SYSTEM, user=USER, schema_name="ReportOutput", schema=SKILL_SCHEMA,
                      context={})


def make(cls: type, api: FakeApi, **kw: Any) -> Any:
    return cls(api_key=API_KEY, model=kw.pop("model", None), http_client=api.client(), max_retries=0, **kw)


async def expect_error(provider: Any, *fragments: str) -> str:
    with pytest.raises(ProviderError) as exc:
        await provider.generate(request())
    msg = str(exc.value)
    for f in fragments:
        assert f in msg, msg
    assert API_KEY not in msg
    return msg


def gemini_ok(text: str | None = None, finish: str = "STOP", **extra: Any) -> httpx2.Response:
    body = {
        "candidates": [
            {
                "content": {
                    "role": "model",
                    "parts": [{"text": text if text is not None else json.dumps(SKILL_JSON)}],
                },
                "finishReason": finish,
                "index": 0,
            }
        ],
        "usageMetadata": {
            "promptTokenCount": 120,
            "candidatesTokenCount": 45,
            "thoughtsTokenCount": 30,
            "totalTokenCount": 195,
        },
        "modelVersion": "gemini-2.5-flash",
        "responseId": "resp-1",
        **extra,
    }
    return httpx2.Response(200, json=body)


def anthropic_ok(text: str | None = None, stop_reason: str = "end_turn", **extra: Any) -> httpx2.Response:
    content = [{"type": "thinking", "thinking": "", "signature": "sig"}]
    if text is not None or stop_reason == "end_turn":
        content.append({"type": "text", "text": text if text is not None else json.dumps(SKILL_JSON)})
    body = {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-5",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {
            "input_tokens": 50,
            "output_tokens": 400,
            "cache_creation_input_tokens": 1200,
            "cache_read_input_tokens": 300,
        },
        **extra,
    }
    return httpx2.Response(200, json=body)


def openai_ok(
    content: list[dict[str, Any]] | None = None, status: str = "completed", **extra: Any
) -> httpx2.Response:
    if content is None:
        content = [{"type": "output_text", "text": json.dumps(SKILL_JSON), "annotations": []}]
    body = {
        "id": "resp_1",
        "object": "response",
        "created_at": 1764720000,
        "model": "gpt-5.5-2026-11-01",
        "status": status,
        "output": [
            {"type": "reasoning", "id": "rs_1", "summary": []},
            {
                "type": "message",
                "id": "msg_1",
                "role": "assistant",
                "status": "completed",
                "content": content,
            },
        ],
        "usage": {
            "input_tokens": 900,
            "output_tokens": 210,
            "total_tokens": 1110,
            "input_tokens_details": {"cached_tokens": 0},
            "output_tokens_details": {"reasoning_tokens": 64},
        },
        "error": None,
        "incomplete_details": None,
        "parallel_tool_calls": True,
        "tool_choice": "auto",
        "tools": [],
        "metadata": {},
        **extra,
    }
    return httpx2.Response(200, json=body)


class TestRegistry:
    def test_mock(self):
        assert isinstance(build_provider("mock", api_key=None, model=None), MockProvider)

    @pytest.mark.parametrize(
        ("name", "cls", "default_model"),
        [
            ("gemini", GeminiProvider, "gemini-flash-latest"),
            ("anthropic", AnthropicProvider, "claude-opus-5-5"),
            ("openai", OpenAIProvider, "gpt-5.5"),
        ],
    )
    def test_real_providers(self, name, cls, default_model):
        p = build_provider(name, api_key=API_KEY, model=None)
        assert isinstance(p, cls)
        assert (p.name, p.model, p.is_mock) == (name, default_model, False)
        assert build_provider(name, api_key=API_KEY, model="custom-model").model == "custom-model"

    def test_unknown_provider(self):
        with pytest.raises(ProviderError):
            build_provider("llama", api_key=API_KEY, model=None)

    def test_real_provider_needs_key(self):
        with pytest.raises(ProviderError):
            build_provider("gemini", api_key=None, model=None)


class TestGemini:
    async def test_request_shape_and_parsing(self):
        api = FakeApi(gemini_ok())
        result = await make(GeminiProvider, api, model="gemini-test").generate(request())
        sent = api.requests[0]
        assert sent.method == "POST"
        assert sent.url.host == "generativelanguage.googleapis.com"
        assert sent.url.path.endswith("/models/gemini-test:generateContent")
        assert sent.headers["x-goog-api-key"] == API_KEY
        assert API_KEY not in str(sent.url)
        body = api.body
        assert body["systemInstruction"]["parts"][0]["text"] == SYSTEM
        assert body["contents"][0]["parts"][0]["text"] == USER
        assert body["generationConfig"]["responseMimeType"] == "application/json"
        assert body["generationConfig"]["responseJsonSchema"] == SKILL_SCHEMA
        assert "temperature" not in body["generationConfig"]
        assert "never-send" not in sent.content.decode()

        assert SkillOutput.model_validate(result.data).stance == "bullish"
        assert result.data == SKILL_JSON
        assert json.loads(result.text) == SKILL_JSON
        assert result.model == "gemini-2.5-flash"
        assert (result.input_tokens, result.output_tokens) == (120, 75)

    async def test_prompt_blocked(self):
        api = FakeApi(
            httpx2.Response(200, json={"promptFeedback": {"blockReason": "SAFETY"}, "candidates": []})
        )
        await expect_error(make(GeminiProvider, api), "拒絕", "SAFETY")

    async def test_safety_finish_reason(self):
        api = FakeApi(gemini_ok(text="", finish="SAFETY"))
        await expect_error(make(GeminiProvider, api), "安全政策")

    async def test_truncated(self):
        api = FakeApi(gemini_ok(text='{"skill": "x", "stan', finish="MAX_TOKENS"))
        await expect_error(make(GeminiProvider, api), "長度上限")

    async def test_invalid_json(self):
        api = FakeApi(gemini_ok(text="這不是 JSON"))
        await expect_error(make(GeminiProvider, api), "不是合法 JSON")

    async def test_json_must_be_object(self):
        api = FakeApi(gemini_ok(text="[1, 2]"))
        await expect_error(make(GeminiProvider, api), "不是物件")

    async def test_invalid_key_reported_without_leaking(self):
        err = {
            "error": {"code": 400, "message": f"API key not valid: {API_KEY}", "status": "INVALID_ARGUMENT"}
        }
        api = FakeApi(httpx2.Response(400, json=err))
        await expect_error(make(GeminiProvider, api), "API key 無效")

    async def test_bad_request_detail_is_scrubbed(self):
        err = {
            "error": {"code": 400, "message": f"schema too deep near {API_KEY}", "status": "INVALID_ARGUMENT"}
        }
        api = FakeApi(httpx2.Response(400, json=err))
        msg = await expect_error(make(GeminiProvider, api), "HTTP 400", "schema too deep")
        assert "***" in msg

    @pytest.mark.parametrize(
        ("status", "fragment"), [(429, "速率"), (503, "暫時無法使用"), (404, "找不到模型")]
    )
    async def test_http_errors(self, status, fragment):
        err = {"error": {"code": status, "message": "boom", "status": "X"}}
        await expect_error(make(GeminiProvider, FakeApi(httpx2.Response(status, json=err))), fragment)

    async def test_connection_error(self):
        def fail(request: httpx2.Request) -> httpx2.Response:
            raise httpx2.ConnectError("connection refused", request=request)

        await expect_error(make(GeminiProvider, FakeApi(fail)), "連線失敗")


class TestAnthropic:
    async def test_request_shape_and_parsing(self):
        api = FakeApi(anthropic_ok())
        result = await make(AnthropicProvider, api).generate(request())
        sent = api.requests[0]
        assert sent.url.host == "api.anthropic.com"
        assert sent.url.path == "/v1/messages"
        assert API_KEY in (
            sent.headers.get("x-api-key"),
            sent.headers.get("authorization", "").removeprefix("Bearer "),
        )
        assert FALLBACK_BETA in sent.headers["anthropic-beta"]
        body = api.body
        assert body["model"] == "claude-opus-5-5"
        assert body["system"] == [{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}]
        assert body["messages"] == [{"role": "user", "content": USER}]
        assert body["output_config"] == {"format": {"type": "json_schema", "schema": SKILL_SCHEMA}}
        assert body["thinking"] == {"type": "adaptive"}
        assert body["fallbacks"] == "default"
        assert body["max_tokens"] >= 8000
        for forbidden in ("temperature", "top_p", "top_k", "tools", "tool_choice"):
            assert forbidden not in body
        assert "never-send" not in sent.content.decode()

        assert result.data == SKILL_JSON
        assert result.model == "claude-opus-5-5"
        assert (result.input_tokens, result.output_tokens) == (1550, 400)

    async def test_effort_defaults_high_for_report_writer_only(self):
        api = FakeApi(anthropic_ok())
        provider = make(AnthropicProvider, api)
        await provider.generate(request())
        assert "effort" not in api.body["output_config"]
        await provider.generate(request_for("report-writer"))
        assert api.body["output_config"]["effort"] == "high"
        assert api.body["output_config"]["format"]["type"] == "json_schema"

    async def test_effort_is_configurable(self):
        api = FakeApi(anthropic_ok())
        provider = make(AnthropicProvider, api, effort="low", step_effort={"report-writer": "xhigh"})
        await provider.generate(request())
        assert api.body["output_config"]["effort"] == "low"
        await provider.generate(request_for("report-writer"))
        assert api.body["output_config"]["effort"] == "xhigh"

    async def test_empty_step_effort_keeps_api_default(self):
        api = FakeApi(anthropic_ok())
        await make(AnthropicProvider, api, step_effort={}).generate(request_for("report-writer"))
        assert "effort" not in api.body["output_config"]

    @pytest.mark.parametrize("kw", [{"effort": "extreme"}, {"step_effort": {"report-writer": "HIGH"}}])
    def test_invalid_effort_rejected(self, kw):
        with pytest.raises(ValueError, match="effort"):
            make(AnthropicProvider, FakeApi(anthropic_ok()), **kw)

    async def test_custom_model(self):
        api = FakeApi(anthropic_ok())
        await make(AnthropicProvider, api, model="claude-sonnet-5-5").generate(request())
        assert api.body["model"] == "claude-sonnet-5-5"

    async def test_reports_fallback_model(self):
        content = [
            {"type": "fallback", "from": {"model": "claude-opus-5-5"}, "to": {"model": "claude-opus-5"}},
            {"type": "text", "text": json.dumps(SKILL_JSON)},
        ]
        api = FakeApi(anthropic_ok(content=content, model="claude-opus-5"))
        result = await make(AnthropicProvider, api).generate(request())
        assert result.model == "claude-opus-5"
        assert result.data == SKILL_JSON

    async def test_refusal(self):
        api = FakeApi(
            anthropic_ok(
                stop_reason="refusal",
                content=[],
                stop_details={"type": "refusal", "category": "cyber", "explanation": "declined"},
            )
        )
        await expect_error(make(AnthropicProvider, api), "拒絕", "cyber")

    async def test_refusal_without_details(self):
        api = FakeApi(anthropic_ok(stop_reason="refusal", content=[], stop_details=None))
        msg = await expect_error(make(AnthropicProvider, api), "拒絕")
        assert "None" not in msg

    async def test_truncated(self):
        api = FakeApi(anthropic_ok(text='{"skill": "x"', stop_reason="max_tokens"))
        await expect_error(make(AnthropicProvider, api), "長度上限")

    async def test_invalid_json(self):
        api = FakeApi(anthropic_ok(text="Sure! Here is the analysis."))
        await expect_error(make(AnthropicProvider, api), "不是合法 JSON")

    async def test_no_text_block(self):
        api = FakeApi(anthropic_ok(content=[{"type": "thinking", "thinking": "", "signature": "s"}]))
        await expect_error(make(AnthropicProvider, api), "空白")

    @pytest.mark.parametrize(
        ("status", "etype", "fragment"),
        [
            (401, "authentication_error", "API key 無效"),
            (429, "rate_limit_error", "速率"),
            (529, "overloaded_error", "暫時無法使用"),
            (400, "invalid_request_error", "HTTP 400"),
        ],
    )
    async def test_http_errors(self, status, etype, fragment):
        err = {"type": "error", "error": {"type": etype, "message": f"bad {API_KEY}"}}
        await expect_error(make(AnthropicProvider, FakeApi(httpx2.Response(status, json=err))), fragment)

    async def test_connection_error(self):
        def fail(request: httpx2.Request) -> httpx2.Response:
            raise httpx2.ConnectError("refused", request=request)

        await expect_error(make(AnthropicProvider, FakeApi(fail)), "連線失敗")


class TestOpenAI:
    async def test_request_shape_and_parsing(self):
        api = FakeApi(openai_ok())
        result = await make(OpenAIProvider, api, model="gpt-test").generate(request())
        sent = api.requests[0]
        assert sent.url.host == "api.openai.com"
        assert sent.url.path == "/v1/responses"
        assert sent.headers["authorization"] == f"Bearer {API_KEY}"
        body = api.body
        assert body["model"] == "gpt-test"
        assert body["instructions"] == SYSTEM
        assert body["input"] == USER
        assert body["store"] is False
        assert body["text"] == {
            "format": {"type": "json_schema", "name": "SkillOutput", "schema": SKILL_SCHEMA, "strict": True}
        }
        assert "temperature" not in body
        assert "never-send" not in sent.content.decode()

        assert result.data == SKILL_JSON
        assert result.model == "gpt-5.5-2026-11-01"
        assert (result.input_tokens, result.output_tokens) == (900, 210)

    async def test_refusal(self):
        api = FakeApi(openai_ok(content=[{"type": "refusal", "refusal": "I can't help with that."}]))
        await expect_error(make(OpenAIProvider, api), "拒絕")

    async def test_incomplete(self):
        api = FakeApi(openai_ok(status="incomplete", incomplete_details={"reason": "max_output_tokens"}))
        await expect_error(make(OpenAIProvider, api), "長度上限")

    async def test_content_filter(self):
        api = FakeApi(openai_ok(status="incomplete", incomplete_details={"reason": "content_filter"}))
        await expect_error(make(OpenAIProvider, api), "內容政策")

    async def test_invalid_json(self):
        api = FakeApi(openai_ok(content=[{"type": "output_text", "text": "{oops", "annotations": []}]))
        await expect_error(make(OpenAIProvider, api), "不是合法 JSON")

    @pytest.mark.parametrize(
        ("status", "fragment"), [(401, "API key 無效"), (429, "速率"), (500, "暫時無法使用")]
    )
    async def test_http_errors(self, status, fragment):
        err = {"error": {"message": f"Incorrect API key provided: {API_KEY}", "type": "x", "code": "y"}}
        await expect_error(make(OpenAIProvider, FakeApi(httpx2.Response(status, json=err))), fragment)

    async def test_connection_error(self):
        def fail(request: httpx2.Request) -> httpx2.Response:
            raise httpx2.ConnectError("refused", request=request)

        await expect_error(make(OpenAIProvider, FakeApi(fail)), "連線失敗")


@pytest.mark.parametrize(
    ("cls", "ok"),
    [(GeminiProvider, gemini_ok), (AnthropicProvider, anthropic_ok), (OpenAIProvider, openai_ok)],
)
async def test_generation_times_out(cls, ok):
    async def slow(request: httpx2.Request) -> httpx2.Response:
        await asyncio.sleep(5)
        return ok()

    provider = make(cls, FakeApi(slow), timeout_s=0.2)
    started = asyncio.get_running_loop().time()
    await expect_error(provider, "秒未完成")
    assert asyncio.get_running_loop().time() - started < 2


@pytest.mark.parametrize("cls", [GeminiProvider, AnthropicProvider, OpenAIProvider])
async def test_retries_transient_errors(cls):
    err = {"error": {"code": 503, "message": "busy", "status": "UNAVAILABLE", "type": "overloaded_error"}}
    ok = {GeminiProvider: gemini_ok, AnthropicProvider: anthropic_ok, OpenAIProvider: openai_ok}[cls]()
    api = FakeApi(httpx2.Response(503, json=err, headers={"retry-after-ms": "1"}), ok)
    provider = cls(api_key=API_KEY, model=None, http_client=api.client(), max_retries=1)
    result = await provider.generate(request())
    assert result.data == SKILL_JSON
    assert len(api.requests) == 2
