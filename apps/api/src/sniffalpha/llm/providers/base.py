"""Provider interface shared by mock / gemini / anthropic / openai."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


class ProviderError(Exception):
    """Message is shown to users."""


@dataclass
class LlmRequest:
    step: str
    system: str
    user: str
    schema_name: str
    schema: dict[str, Any]
    context: dict[str, Any] = field(default_factory=dict)


@dataclass
class LlmResult:
    text: str
    data: dict[str, Any]
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None


class Provider(Protocol):
    name: str
    model: str
    is_mock: bool

    async def generate(self, req: LlmRequest) -> LlmResult: ...
