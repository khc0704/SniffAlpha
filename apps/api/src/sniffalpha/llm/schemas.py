"""LLM structured-output schemas (CONTRACTS section 4)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Stance = Literal["bullish", "bearish", "neutral", "mixed", "insufficient_data"]
Confidence = Literal["low", "medium", "high"]
Direction = Literal["bullish", "bearish", "neutral"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Finding(_Strict):
    point: str
    evidence_ids: list[str] = Field(default_factory=list)


class MatrixRow(_Strict):
    signal: str
    direction: Direction
    agrees: bool | None
    note: str
    evidence_ids: list[str] = Field(default_factory=list)


class SkillOutput(_Strict):
    skill: str
    stance: Stance
    confidence: Confidence
    findings: list[Finding] = Field(default_factory=list)
    risks: list[Finding] = Field(default_factory=list)
    matrix: list[MatrixRow] = Field(default_factory=list)
    notes: str = ""


class KeyEvidence(_Strict):
    claim: str
    evidence_ids: list[str] = Field(default_factory=list)


class Scenario(_Strict):
    name: str
    trigger: str
    implication: str
    evidence_ids: list[str] = Field(default_factory=list)


class Invalidation(_Strict):
    condition: str
    evidence_ids: list[str] = Field(default_factory=list)


class PortfolioItem(_Strict):
    symbol: str
    note: str


class PortfolioImpact(_Strict):
    summary: str
    items: list[PortfolioItem] = Field(default_factory=list)


class Section(_Strict):
    heading: str
    body_md: str
    evidence_ids: list[str] = Field(default_factory=list)


class ReportOutput(_Strict):
    title: str
    summary: str
    direction: Direction
    confidence: Confidence
    confidence_reason: str
    horizon: Literal["intraday", "swing", "position"]
    key_evidence: list[KeyEvidence] = Field(default_factory=list)
    cross_validation: list[MatrixRow] = Field(default_factory=list)
    counter_arguments: list[Finding] = Field(default_factory=list)
    scenarios: list[Scenario] = Field(default_factory=list)
    invalidation: list[Invalidation] = Field(default_factory=list)
    portfolio_impact: PortfolioImpact | None = None
    sections: list[Section] = Field(default_factory=list)
    disclaimer: str = "本報告為內部研究參考，不構成投資建議。"


def strict_json_schema(model: type[BaseModel]) -> dict[str, Any]:
    """Inline, all-required, additionalProperties=false schema usable by every provider's
    structured-output mode (no $ref / $defs, no defaults)."""
    schema = model.model_json_schema()
    defs = schema.pop("$defs", {})

    def resolve(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                name = node["$ref"].split("/")[-1]
                return resolve(dict(defs[name]))
            out = {k: resolve(v) for k, v in node.items() if k not in ("default", "title")}
            if out.get("type") == "object" and "properties" in out:
                out["required"] = list(out["properties"].keys())
                out["additionalProperties"] = False
            return out
        if isinstance(node, list):
            return [resolve(x) for x in node]
        return node

    return resolve(schema)
